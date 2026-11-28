from django.shortcuts import get_object_or_404, render, reverse, redirect
from django.views import generic, View
from django.contrib import messages
from django.db.models import Q
from django.http import JsonResponse
from .models import AllProducts, CategoryGroupings, SubCategory, PromotionalLabel, PuffCount
from reviews.models import ProductReviews
from reviews.forms import ProductReviewForm
from .forms import ProductForm


def search_suggestions(request):
    """AJAX endpoint returning JSON suggestions for the search bar."""
    q = request.GET.get('q', '').strip()
    if len(q) < 2:
        return JsonResponse({'brands': [], 'puffs': [], 'products': []})

    brands = list(
        SubCategory.objects.filter(
            Q(friendly_name__icontains=q) | Q(name__icontains=q)
        ).values_list('friendly_name', flat=True)[:5]
    )
    puffs = list(
        PuffCount.objects.filter(name__icontains=q).values_list('name', flat=True)[:5]
    )
    prods = []
    for p in AllProducts.objects.filter(
        Q(name__icontains=q) | Q(description__icontains=q) | Q(brand__icontains=q)
    ).select_related('category', 'sub_category')[:6]:
        prods.append({
            'id': p.id,
            'name': p.name,
            'brand': p.brand or '',
            'flavour': p.flavour_name or '',
            'puffs': p.puffs_count or '',
            'price': f"{p.price:.2f}" if p.price else "0.00",
            'image': p.effective_image,
            'slug': p.slug,
            'category': p.category.name if p.category else '',
        })

    return JsonResponse({'brands': brands, 'puffs': puffs, 'products': prods})


class AllProductsView(generic.ListView):
    """"
    View to return all products with Category, Brand and Promotional Label filters.
    """

    model = AllProducts
    template_name = 'products/products.html'
    context_object_name = 'products'
    paginate_by = 12
    sort = None
    current_ordering = None
    query = None
    categories = None
    subcategories = None
    current_brand = None
    current_puffs = None
    current_flavour = None
    current_label = None
    clearance = None

    def get_ordering(self, *args, **kwargs):
        """
        Returns the ordering of the products
        """

        if self.request.GET.get('ordering'):
            sort_by = self.request.GET['ordering']
            self.sort = sort_by
            if sort_by == 'name':
                sort_by = self.request.GET.get('sort_by', 'name')
            elif sort_by == 'price':
                sort_by = self.request.GET.get('ordering', 'price')
            elif sort_by == 'current_rating':
                sort_by = self.request.GET.get('ordering', 'current_rating')
        else:
            sort_by = '-id'

        return sort_by

    def get_queryset(self, *args, **kwargs):
        """
        Returns all products filtered by Category, Brand, Label, and Search Query.
        """

        products = super(AllProductsView, self).get_queryset(*args, **kwargs)

        ordering = self.get_ordering()
        self.current_ordering = ordering

        if self.request.GET:

            if 'clearance' in self.request.GET:
                products = products.filter(
                    Q(has_sale=True) | Q(description__icontains='Clearance') | Q(description__icontains='SALE')
                )
                self.clearance = True

            # Category filtering
            if 'category' in self.request.GET:
                cat_param = self.request.GET['category'].strip()
                if cat_param and cat_param != 'all':
                    self.categories = cat_param.split(',')
                    products = products.filter(category__name__in=self.categories)

            # SubCategory filtering
            if 'subcategory' in self.request.GET:
                subcat_param = self.request.GET['subcategory'].strip()
                if subcat_param and subcat_param != 'all':
                    self.subcategories = subcat_param.split(',')
                    products = products.filter(sub_category__name__in=self.subcategories)

            # Brand filtering (filter by brand string or subcategory friendly name)
            if 'brand' in self.request.GET:
                brand_val = self.request.GET['brand'].strip()
                if brand_val and brand_val != 'all':
                    self.current_brand = brand_val
                    products = products.filter(
                        Q(brand__iexact=brand_val) |
                        Q(sub_category__name__iexact=brand_val) |
                        Q(sub_category__friendly_name__iexact=brand_val)
                    )

            # Puff filtering (e.g. 60k puff, 60,000 Puffs)
            if 'puffs' in self.request.GET:
                puffs_val = self.request.GET['puffs'].strip()
                if puffs_val and puffs_val != 'all':
                    self.current_puffs = puffs_val
                    # Match in description (JSON properties) or name
                    products = products.filter(
                        Q(description__icontains=puffs_val) |
                        Q(name__icontains=puffs_val)
                    )

            # Flavour filtering (e.g. juicy peach, bomb blue razz)
            if 'flavour' in self.request.GET:
                flavour_val = self.request.GET['flavour'].strip()
                if flavour_val and flavour_val != 'all':
                    self.current_flavour = flavour_val
                    products = products.filter(
                        Q(description__icontains=flavour_val) |
                        Q(name__icontains=flavour_val)
                    )

            # Promotional Label filtering
            if 'label' in self.request.GET:
                label_val = self.request.GET['label'].strip()
                if label_val and label_val != 'all':
                    self.current_label = label_val
                    products = products.filter(
                        Q(description__icontains=label_val) |
                        Q(name__icontains=label_val)
                    )

            # Search query
            if 'q' in self.request.GET:
                self.query = self.request.GET['q'].strip()
                if not self.query:
                    messages.error(self.request, "You didn't enter any search criteria!")
                else:
                    queries = (
                        Q(name__icontains=self.query) |
                        Q(description__icontains=self.query) |
                        Q(brand__icontains=self.query)
                    )
                    products = products.filter(queries)

        # Default to Disposables if no category/clearance/label/search is set
        has_specific_filter = any(k in self.request.GET for k in ['category', 'clearance', 'label', 'q', 'brand', 'all'])
        if not has_specific_filter:
            self.categories = ['disposables']
            products = products.filter(category__name='disposables')

        return products.order_by(self.current_ordering)

    def get_context_data(self, **kwargs):
        """
        Extends the ListView context with categories, brands, and promotional labels for storefront filters.
        """

        context = super().get_context_data(**kwargs)
        context['current_ordering'] = self.current_ordering
        context['search_query'] = self.query
        context['current_categories'] = self.categories
        context['current_subcategories'] = self.subcategories
        context['current_brand'] = self.current_brand
        context['current_puffs'] = self.current_puffs
        context['current_flavour'] = self.current_flavour
        context['current_label'] = self.current_label
        context['clearance'] = self.clearance

        # Determine active tab
        if self.clearance:
            active_tab = 'clearance'
        elif self.current_label and 'HOT' in self.current_label.upper():
            active_tab = 'hot_deals'
        elif self.categories and len(self.categories) > 0:
            active_tab = self.categories[0].lower()
        else:
            active_tab = 'disposables'
        context['active_tab'] = active_tab
        context['current_brand'] = self.current_brand
        context['current_puffs'] = self.current_puffs
        context['current_flavour'] = self.current_flavour
        context['current_label'] = self.current_label
        context['clearance'] = self.clearance
        
        # Disposables hierarchical tree with representative images: Brand -> Puff count -> List of Products (flavours)
        disposables_prods = AllProducts.objects.filter(category__name='disposables').select_related('sub_category')
        disposables_tree = {}
        for p in disposables_prods:
            b_name = p.brand or (p.sub_category.friendly_name if p.sub_category else 'Other Brands')
            puffs_label = p.puffs_count or 'Standard Puffs'
            disposables_tree.setdefault(b_name, {}).setdefault(puffs_label, []).append(p)
        context['disposables_tree'] = disposables_tree

        # Detailed Disposables Explorer structure with images at each step
        active_disp_brand = self.current_brand or (self.request.GET.get('disp_brand', '').strip() if hasattr(self, 'request') else '')
        active_disp_puffs = self.current_puffs or (self.request.GET.get('disp_puffs', '').strip() if hasattr(self, 'request') else '')
        
        disp_brands_list = []
        for b_name, puffs_dict in disposables_tree.items():
            total_b_prods = sum(len(plist) for plist in puffs_dict.values())
            # Brand representative image (from first product of that brand)
            b_first_img = ''
            for plist in puffs_dict.values():
                for p in plist:
                    if p.effective_image:
                        b_first_img = p.effective_image
                        break
                if b_first_img:
                    break
            disp_brands_list.append({
                'name': b_name,
                'count': total_b_prods,
                'image': b_first_img,
                'puffs_dict': puffs_dict
            })
        
        context['disp_brands_list'] = disp_brands_list
        context['active_disp_brand'] = active_disp_brand
        context['active_disp_puffs'] = active_disp_puffs

        # Determine current target category for the hierarchy flow
        target_category_slug = self.categories[0] if (self.categories and len(self.categories) > 0) else 'disposables'
        if target_category_slug not in ['disposables', 'pods', 'juice', 'other']:
            target_category_slug = 'disposables'

        # Structured Hierarchy Flow: Brand -> Puff Count -> Flavours -> Product Details
        # Only activate the flow when browsing categories, not when searching or on clearance/deals
        import json, re
        disp_flow = []
        is_browsing_category = bool(
            not self.query and
            not self.clearance and
            not (self.current_label and 'HOT' in self.current_label.upper()) and
            not self.request.GET.get('all')
        )

        if is_browsing_category:
            cat_products = list(AllProducts.objects.filter(category__name=target_category_slug).select_related('sub_category'))
            # Group products by brand name
            brand_map = {}
            for p in cat_products:
                if p.sub_category and (p.sub_category.friendly_name or p.sub_category.name):
                    b_name = p.sub_category.friendly_name or p.sub_category.name
                elif p.brand:
                    b_name = p.brand
                else:
                    b_name = 'Other Brands'
                brand_map.setdefault(b_name, []).append(p)

            for b_name in sorted(brand_map.keys()):
                b_prods = brand_map[b_name]
                b_slug = re.sub(r'[^a-zA-Z0-9]+', '-', b_name.lower()).strip('-')

                b_img = ''
                for p in b_prods:
                    if p.effective_image:
                        b_img = p.effective_image
                        break

                puffs_map = {}
                for p in b_prods:
                    pfl = p.puffs_count or 'Standard Puffs'
                    puffs_map.setdefault(pfl, []).append(p)

                puffs_list = []
                for pfl, plist in puffs_map.items():
                    pfl_slug = re.sub(r'[^a-zA-Z0-9]+', '-', pfl.lower()).strip('-')
                    # Sort flavours strictly alphabetically A-Z
                    plist_sorted = sorted(plist, key=lambda x: (x.flavour_name or x.name or '').strip().lower())
                    
                    pfl_img = ''
                    for p in plist_sorted:
                        if p.effective_image:
                            pfl_img = p.effective_image
                            break

                    puffs_list.append({
                        'label': pfl,
                        'slug': pfl_slug,
                        'price': f"{plist_sorted[0].price:.2f}" if (plist_sorted and plist_sorted[0].price is not None) else "0.00",
                        'count': len(plist_sorted),
                        'image': pfl_img,
                        'flavours': [{
                            'id': p.id,
                            'flavour_name': p.flavour_name,
                            'name': p.name,
                            'type': (p.custom_properties.get('FlavourType') or ('ice' if 'ice' in (p.flavour_name or p.name).lower() else 'non-ice')).lower(),
                            'price': f"{p.price:.2f}" if p.price is not None else "0.00",
                            'image': p.effective_image,
                            'stock_level': p.stock_level,
                            'in_stock': p.in_stock,
                            'puffs': pfl,
                            'specs': f"{pfl} • Rechargeable • 100% Authentic Thames Vape"
                        } for p in plist_sorted]
                    })

                puffs_list.sort(key=lambda x: x['label'])

                disp_flow.append({
                    'name': b_name,
                    'slug': b_slug,
                    'image': b_img,
                    'total_flavours': len(b_prods),
                    'puffs_list': puffs_list
                })

        context['disp_flow'] = disp_flow
        context['disp_flow_json'] = json.dumps(disp_flow)
        context['target_category_slug'] = target_category_slug
        
        # Available puffs with images for the active brand
        active_puffs_items = []
        target_brand = active_disp_brand or (disp_brands_list[0]['name'] if disp_brands_list else '')
        if target_brand and target_brand in disposables_tree:
            for pfl, plist in disposables_tree[target_brand].items():
                active_puffs_items.append({
                    'label': pfl,
                    'count': len(plist),
                    'image': plist[0].effective_image if plist else '',
                    'products': plist
                })
        context['active_puffs_items'] = active_puffs_items
        context['active_brand_puffs'] = disposables_tree.get(target_brand, {})

        # Dynamic filter dropdown collections
        context['all_categories'] = CategoryGroupings.objects.all().order_by('id')
        context['all_brands'] = SubCategory.objects.all().order_by('friendly_name')
        context['all_labels'] = PromotionalLabel.objects.all().order_by('name')
        context['disposable_brands'] = SubCategory.objects.filter(category__name='disposables').order_by('friendly_name')

        return context


class ProductDetails(View):
    """"
    View to return a single product
    """

    def get(self, request, slug, *args, **kwargs):
        """"
        Returns a single product and it details
        """

        individual_product = get_object_or_404(AllProducts, slug=slug)
        slug = individual_product.slug
        form = ProductReviewForm()

        reviews = ProductReviews.objects.filter(product=individual_product.id)

        context = {
            'product': individual_product,
            'review_form': form,
            'reviews': reviews,
        }

        return render(
            request,
            'products/product-detail.html', context)


class EditExistingProduct(View):
    """"
    View to edit an existing product via a form
    """

    def get(self, request, slug, *args, **kwargs):
        """"
        Returns a single product and it details in a form for editing
        """

        if not request.user.is_superuser:

            messages.error(request, 'Sorry, only store owners can do that.')
            return redirect(reverse('home'))

        individual_product = get_object_or_404(AllProducts, slug=slug)
        slug = individual_product.slug
        form = ProductForm(instance=individual_product)

        context = {
            'product': individual_product,
            'form': form,
        }

        return render(
            request,
            'products/edit-product.html', context)

    def post(self, request, slug, *args, **kwargs):
        """"
        Posts the edited details to the database
        """

        individual_product = get_object_or_404(AllProducts, slug=slug)
        slug = individual_product.slug
        form = ProductForm(request.POST, request.FILES,
                           instance=individual_product)

        if form.is_valid():

            form.save()
            messages.success(request, 'Product Updated Successfully!')

            return redirect(reverse('product_detail', args=[slug]))

        else:

            messages.error(
                request,
                'Failed to update product. Please ensure the form is valid.')

            return render(
                request,
                'products/edit-product.html', {'form': form})


class DeleteProduct(View):
    """"
    View to delete a product
    """
    @staticmethod
    def get(request, *args, **kwargs):
        """"
        Deletes a product from the database
        but restricts this action to superusers
        """

        if not request.user.is_superuser:

            messages.error(request, 'Sorry, only store owners can\
                 delete products.')

            return redirect(reverse('home'))

        individual_product = get_object_or_404(
            AllProducts, id=kwargs['product_id'])

        individual_product.delete()

        messages.success(request, 'Product Deleted Successfully!')

        return redirect(reverse('products'))
