import csv
import io
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.urls import reverse

from dishes.models import Dish
from restaurants.models import Restaurant
from reviews.models import HumanReview
from tagging.exporter import OUTPUT_COLUMNS, generate_tags_csv_bytes
from tagging.importer import import_validated_rows, validate_and_parse_csv
from tagging.models import DishPrediction
from tagging.services import classify_dish, process_all_dishes

User = get_user_model()


class ClassifierUnitTests(TestCase):
    def test_diet_classification_english_and_hindi(self):
        # Non-veg Hindi & English
        res_chicken = classify_dish('Murgh Dum Biryani', 'Basmati rice and chicken marinated in curd.')
        self.assertEqual(res_chicken['predicted_diet'], 'non-veg')

        res_hindi_fish = classify_dish('मछली करी', 'ताज़ी मछली और मसाले')
        self.assertEqual(res_hindi_fish['predicted_diet'], 'non-veg')

        # Egg Hindi & English
        res_egg = classify_dish('Egg Fried Rice', 'Rice stir fried with scrambled egg and soy sauce.')
        self.assertEqual(res_egg['predicted_diet'], 'egg')
        self.assertFalse(res_egg['needs_review'])

        res_hindi_egg = classify_dish('अंडा भुर्जी', 'प्याज और अंडा के साथ')
        self.assertEqual(res_hindi_egg['predicted_diet'], 'egg')

        # Meat takes precedence over egg
        caesar = classify_dish(
            'Chicken Caesar Salad',
            'Romaine, grilled chicken, croutons, parmesan and a dressing of egg yolk and anchovy.',
        )
        self.assertEqual(caesar['predicted_diet'], 'non-veg')
        self.assertEqual(caesar['dairy_status'], 'yes')
        self.assertEqual(caesar['gluten_status'], 'yes')
        self.assertEqual(caesar['nuts_status'], 'no')
        self.assertFalse(caesar['needs_review'])

    def test_negation_and_false_positive_guards(self):
        # Eggless must NOT classify as egg
        eggless = classify_dish('Eggless Chocolate Cake', 'Chocolate cake, no egg.')
        self.assertNotEqual(eggless['predicted_diet'], 'egg')
        self.assertTrue(eggless['needs_review'])

        # Coconut milk must NOT trigger dairy=yes
        meen = classify_dish('Meen Curry', 'Kerala style fish curry with coconut milk and kokum.')
        self.assertEqual(meen['predicted_diet'], 'non-veg')
        self.assertNotEqual(meen['dairy_status'], 'yes')

        # Rice flour must NOT trigger gluten=yes by itself
        rice_snack = classify_dish('Appam', 'Steamed crepe made with rice flour, coconut milk and salt.')
        self.assertEqual(rice_snack['gluten_status'], 'no')
        self.assertEqual(rice_snack['dairy_status'], 'no')

    def test_allergen_detection_nuts_dairy_gluten(self):
        halwa = classify_dish('Gajar ka Halwa', 'Carrots slow cooked in milk and ghee with almonds.')
        self.assertEqual(halwa['predicted_diet'], 'veg')
        self.assertEqual(halwa['nuts_status'], 'yes')
        self.assertEqual(halwa['dairy_status'], 'yes')
        self.assertEqual(halwa['gluten_status'], 'no')
        self.assertFalse(halwa['needs_review'])

        hindi_allergens = classify_dish(
            'बादाम रबड़ी ब्रेड',
            'दूध, घी, बादाम, काजू और मैदा ब्रेड के साथ तैयार',
        )
        self.assertEqual(hindi_allergens['nuts_status'], 'yes')
        self.assertEqual(hindi_allergens['dairy_status'], 'yes')
        self.assertEqual(hindi_allergens['gluten_status'], 'yes')

    def test_never_assume_veg_from_name_or_allergen_free_on_unknown(self):
        empty_paratha = classify_dish('Aloo Paratha', '')
        self.assertEqual(empty_paratha['predicted_diet'], 'unknown')
        self.assertEqual(empty_paratha['nuts_status'], 'unknown')
        self.assertEqual(empty_paratha['dairy_status'], 'unknown')
        self.assertEqual(empty_paratha['gluten_status'], 'yes')
        self.assertTrue(empty_paratha['needs_review'])

        empty_mystery = classify_dish("Chef's Special", '')
        self.assertEqual(empty_mystery['predicted_diet'], 'unknown')
        self.assertEqual(empty_mystery['nuts_status'], 'unknown')
        self.assertEqual(empty_mystery['dairy_status'], 'unknown')
        self.assertEqual(empty_mystery['gluten_status'], 'unknown')
        self.assertTrue(empty_mystery['needs_review'])

        vague = classify_dish('Veg Burger', 'Classic burger.')
        self.assertEqual(vague['predicted_diet'], 'unknown')
        self.assertTrue(vague['needs_review'])

        conflict_mayo = classify_dish(
            'Veg Club Sandwich',
            'Triple decker sandwich with vegetables, cheese and mayonnaise.',
        )
        self.assertEqual(conflict_mayo['predicted_diet'], 'unknown')
        self.assertTrue(conflict_mayo['needs_review'])

        secret = classify_dish("Grandma's Recipe", 'A family favourite.')
        self.assertEqual(secret['predicted_diet'], 'unknown')
        self.assertTrue(secret['needs_review'])


class CsvValidationAndExportTests(TestCase):
    def test_csv_validation_utf8_hindi_empty_and_duplicates(self):
        sample_csv = (
            'id,restaurant,dish_name,description,price\n'
            'T-001,Spice Route,पनीर टिक्का,"पनीर, दही और मसाले",240\n'
            'T-002,Udupi Corner,Idli Sambar,,120\n'
            'T-001,Spice Route,Duplicate Dish,Desc,100\n'
            'T-003,Coastal Kitchen,Fish Fry,Fried fish,bad_price\n'
        ).encode('utf-8')

        parsed = validate_and_parse_csv(sample_csv, strict_dataset_counts=False)
        self.assertFalse(parsed['is_valid'])
        self.assertEqual(parsed['stats']['valid_rows'], 2)
        self.assertEqual(parsed['stats']['duplicate_rows'], 1)
        self.assertEqual(parsed['stats']['failed_rows'], 2)
        self.assertEqual(parsed['stats']['empty_description_count'], 1)

        # Non-UTF-8 rejection
        bad_bytes = b'\xff\xfeid,restaurant,dish_name,description,price\n'
        bad_parsed = validate_and_parse_csv(bad_bytes)
        self.assertFalse(bad_parsed['is_valid'])
        self.assertIn('UTF-8', bad_parsed['errors'][0])

    def test_import_process_human_review_and_export(self):
        csv_data = (
            'id,restaurant,dish_name,description,price\n'
            'D-101,Green Leaf Cafe,Greek Salad,"Cucumber, tomato, olives and feta with olive oil.",180\n'
            'D-102,The Bake House,Chocolate Cake,,220\n'
        ).encode('utf-8')
        parsed = validate_and_parse_csv(csv_data, strict_dataset_counts=False)
        self.assertTrue(parsed['is_valid'])

        summary = import_validated_rows(parsed['rows'])
        self.assertEqual(summary['imported_dishes'], 2)
        self.assertEqual(Restaurant.objects.count(), 2)

        stats = process_all_dishes()
        self.assertEqual(stats['auto_tagged'], 1)
        self.assertEqual(stats['needs_review'], 1)

        # Export before review: D-102 must have empty fields and needs_review=yes
        raw_bytes, validation = generate_tags_csv_bytes(write_to_disk=False)
        self.assertTrue(validation['is_valid'])
        rows = list(csv.reader(io.StringIO(raw_bytes.decode('utf-8'))))
        self.assertEqual(rows[0], OUTPUT_COLUMNS)
        self.assertEqual(rows[1], ['D-101', 'veg', 'no', 'yes', 'no', 'no'])
        self.assertEqual(rows[2], ['D-102', '', '', '', '', 'yes'])

        # Human review approves D-102 while keeping DishPrediction unchanged
        dish_102 = Dish.objects.get(original_dish_id='D-102')
        reviewer = User.objects.create_user(username='reviewer1', password='pass12345')
        HumanReview.objects.create(
            dish=dish_102,
            reviewer=reviewer,
            approved_diet='veg',
            approved_nuts='no',
            approved_dairy='yes',
            approved_gluten='yes',
            review_notes='Confirmed eggless sponge with dairy and wheat flour.',
            review_status='approved',
        )
        dish_102.processing_status = 'reviewed'
        dish_102.save()

        # AI prediction remains untouched
        pred_102 = DishPrediction.objects.get(dish=dish_102)
        self.assertTrue(pred_102.needs_review)
        self.assertEqual(pred_102.predicted_diet, 'unknown')

        # Re-export uses human-approved labels
        raw_bytes_after, validation_after = generate_tags_csv_bytes(write_to_disk=False)
        self.assertTrue(validation_after['is_valid'])
        rows_after = list(csv.reader(io.StringIO(raw_bytes_after.decode('utf-8'))))
        self.assertEqual(rows_after[2], ['D-102', 'veg', 'no', 'yes', 'yes', 'no'])

    def test_provided_menu_csv_300_rows_full_pipeline(self):
        menu_path = Path(settings.DATASET_DIR) / 'menu.csv'
        self.assertTrue(menu_path.exists(), 'dataset/menu.csv must exist.')

        parsed = validate_and_parse_csv(menu_path.read_bytes(), strict_dataset_counts=True)
        self.assertTrue(parsed['is_valid'], f"Errors: {parsed['errors']}")
        self.assertEqual(parsed['stats']['valid_rows'], 300)
        self.assertEqual(parsed['stats']['restaurant_count'], 8)

        import_validated_rows(parsed['rows'])
        self.assertEqual(Dish.objects.count(), 300)
        self.assertEqual(Restaurant.objects.count(), 8)

        process_all_dishes()
        csv_bytes, validation = generate_tags_csv_bytes(write_to_disk=False)
        self.assertTrue(validation['is_valid'], f"Export errors: {validation['errors']}")
        self.assertEqual(validation['input_count'], 300)
        self.assertEqual(validation['output_count'], 300)

        decoded = csv_bytes.decode('utf-8')
        reader = list(csv.reader(io.StringIO(decoded)))
        self.assertEqual(reader[0], ['id', 'diet', 'nuts', 'dairy', 'gluten', 'needs_review'])
        data_rows = reader[1:]
        self.assertEqual(len(data_rows), 300)

        expected_ids = [r['id'] for r in parsed['rows']]
        actual_ids = [r[0] for r in data_rows]
        self.assertEqual(actual_ids, expected_ids)

        for row in data_rows:
            self.assertEqual(len(row), 6)
            _, diet, nuts, dairy, gluten, needs_review = row
            self.assertIn(needs_review, ('yes', 'no'))
            if needs_review == 'yes':
                self.assertEqual([diet, nuts, dairy, gluten], ['', '', '', ''])
            else:
                self.assertIn(diet, ('veg', 'egg', 'non-veg'))
                self.assertIn(nuts, ('yes', 'no'))
                self.assertIn(dairy, ('yes', 'no'))
                self.assertIn(gluten, ('yes', 'no'))


class WebWorkflowTests(TestCase):
    def setUp(self):
        self.client = Client()

    def test_upload_process_review_and_download_views(self):
        dash_direct = self.client.get(reverse('reports:dashboard'))
        self.assertEqual(dash_direct.status_code, 200)
        csv_content = (
            'id,restaurant,dish_name,description,price\n'
            'W-001,Udupi Corner,Fresh Lime Soda,"Lime juice with soda, sweet or salted.",90\n'
            'W-002,The Bake House,Mystery Sweet,,150\n'
        ).encode('utf-8')
        uploaded = SimpleUploadedFile('menu.csv', csv_content, content_type='text/csv')
        resp = self.client.post(reverse('tagging:upload'), {'file': uploaded, 'action': 'import'})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Dish.objects.count(), 2)

        resp_proc = self.client.post(reverse('tagging:process'))
        self.assertEqual(resp_proc.status_code, 302)

        dish_w2 = Dish.objects.get(original_dish_id='W-002')
        self.assertEqual(dish_w2.processing_status, 'review')

        resp_rev = self.client.post(
            reverse('reviews:detail', kwargs={'pk': dish_w2.pk}),
            {
                'action': 'approve',
                'approved_diet': 'veg',
                'approved_nuts': 'yes',
                'approved_dairy': 'yes',
                'approved_gluten': 'no',
                'review_notes': 'Verified with kitchen.',
            },
        )
        self.assertEqual(resp_rev.status_code, 302)
        dish_w2.refresh_from_db()
        self.assertEqual(dish_w2.processing_status, 'reviewed')

        resp_dl = self.client.get(reverse('reports:download_tags'))
        self.assertEqual(resp_dl.status_code, 200)
        self.assertIn('attachment; filename="tags.csv"', resp_dl['Content-Disposition'])
        lines = resp_dl.content.decode('utf-8').strip().splitlines()
        self.assertEqual(len(lines), 3)
        self.assertEqual(lines[0], 'id,diet,nuts,dairy,gluten,needs_review')

        dash_resp = self.client.get(reverse('reports:dashboard'))
        self.assertEqual(dash_resp.status_code, 200)
        rep_resp = self.client.get(reverse('reports:final_report'))
        self.assertEqual(rep_resp.status_code, 200)
