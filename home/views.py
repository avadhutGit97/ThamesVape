from django.views.generic.base import TemplateView
from products.models import AllProducts, CategoryGroupings, SubCategory


class HomePage(TemplateView):
    """
    View to return index page with featured ThamesVape products and categories.
    """
    template_name = 'home/index.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # 5 Core Categories
        context['categories'] = CategoryGroupings.objects.all().order_by('id')
        
        # Brands under Disposables (Orbito, Flavour Beast, STLTH Geek Bar)
        context['disposable_brands'] = SubCategory.objects.filter(
            category__name='disposables'
        ).order_by('friendly_name')

        # Live products
        context['featured_disposables'] = AllProducts.objects.filter(
            category__name='disposables'
        ).order_by('-id')[:8]

        context['recent_products'] = AllProducts.objects.all().order_by('-id')[:12]
        
        context['clearance_deals'] = AllProducts.objects.filter(
            has_sale=True
        ).order_by('-id')[:8]

        return context
