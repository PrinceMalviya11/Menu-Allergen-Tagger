from django import forms
from .models import Dish


class DishForm(forms.ModelForm):
    class Meta:
        model = Dish
        fields = [
            'original_dish_id',
            'restaurant',
            'dish_name',
            'description',
            'price',
            'language',
        ]
        widgets = {
            'original_dish_id': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. D-301'}),
            'restaurant': forms.Select(attrs={'class': 'form-select'}),
            'dish_name': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'price': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0'}),
            'language': forms.Select(attrs={'class': 'form-select'}),
        }
