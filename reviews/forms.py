from django import forms
from .models import HumanReview


class HumanReviewForm(forms.ModelForm):
    class Meta:
        model = HumanReview
        fields = [
            'approved_diet',
            'approved_nuts',
            'approved_dairy',
            'approved_gluten',
            'review_notes',
        ]
        widgets = {
            'approved_diet': forms.Select(attrs={'class': 'form-select'}),
            'approved_nuts': forms.Select(attrs={'class': 'form-select'}),
            'approved_dairy': forms.Select(attrs={'class': 'form-select'}),
            'approved_gluten': forms.Select(attrs={'class': 'form-select'}),
            'review_notes': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 3,
                    'placeholder': 'Add evidence, kitchen verification notes, or reason for rejection...',
                }
            ),
        }
