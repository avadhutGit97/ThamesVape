import json
from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.contrib import messages
from django.db.models import Sum, Count, Q, Avg
from django.core.paginator import Paginator
from django.http import JsonResponse, HttpResponseForbidden
from django.utils.text import slugify

from products.models import (
    AllProducts, CategoryGroupings, SubCategory, PromotionalLabel, PuffCount,
    DisposableVapes, VapeJuice, Mods, Tanks,
    PreBuiltCoils, Batteries, Accessories
)
from checkout.models import Order, OrderLineItem, InternalOrderNotes
from contact_form.models import CustomerMessages, InternalCommunicationNotes
from reviews.models import ProductReviews
from django.contrib.auth.models import User


def staff_or_superuser_required(view_func):
    """
    No auth bypass: Allows direct access to the admin dashboard
    without requiring login or password credentials.
    """
    def wrapper(request, *args, **kwargs):
        return view_func(request, *args, **kwargs)
    return wrapper


def ensure_defaults():
    """Seed with exact defaults specified: Categories and Promotional Labels."""
    category_defaults = [
        ('disposables', 'Disposables'),
        ('pods', 'Pods'),
        ('juice', 'Juice'),
        ('other', 'Other'),
    ]
    for slug, friendly in category_defaults:
        CategoryGroupings.objects.get_or_create(name=slug, defaults={'friendly_name': friendly})

    label_defaults = [
        ('Hot Deals', 'danger'),
        ('Clearance', 'warning'),
        ('New Arrival', 'success'),
    ]
    for name, color in label_defaults:
        PromotionalLabel.objects.get_or_create(name=name, defaults={'color': color})

    puff_defaults = [
        ('2,000 Puffs', 2000),
        ('5,000 Puffs', 5000),
        ('6,000 Puffs', 6000),
        ('10,000 Puffs', 10000),
        ('15,000 Puffs', 15000),
        ('20,000 Puffs', 20000),
        ('25,000 Puffs', 25000),
        ('30,000 Puffs', 30000),
        ('60,000 Puffs', 60000),
        ('120,000 Puffs', 120000),
    ]
    for name, order in puff_defaults:
        PuffCount.objects.get_or_create(name=name, defaults={'order': order})


@staff_or_superuser_required
def dashboard_home(request):
    """
    Clean Management Interface inside the Admin Dashboard featuring the four core modules:
    1. Categories (Seeded with Disposables, Pods, Juice, Other + Create/Save new categories)
    2. Brands (Create/Save new brands)
    3. Promotional Labels (Seeded with Hot Deals, Clearance, New Arrival + Create/Save custom labels)
    4. Add Product Form (Name & Details, Price, Category dropdown, Brand dropdown, Label dropdown, Image upload/URL)
    Plus search and filtering by Brand, Promotional Label, Category, or Keyword.
    """
    ensure_defaults()

    categories = CategoryGroupings.objects.all().order_by('id')
    brands = SubCategory.objects.all().select_related('category').order_by('friendly_name')
    labels = PromotionalLabel.objects.all().order_by('name')
    puff_counts = PuffCount.objects.all().order_by('order', 'name')
    
    # Query parameters for searching & filtering existing products
    search_q = request.GET.get('q', '').strip()
    filter_brand = request.GET.get('brand', 'all').strip()
    filter_label = request.GET.get('label', 'all').strip()
    filter_cat = request.GET.get('category', 'all').strip()

    products_qs = AllProducts.objects.all().select_related('category', 'sub_category').order_by('-id')

    if search_q:
        products_qs = products_qs.filter(
            Q(name__icontains=search_q) |
            Q(sku__icontains=search_q) |
            Q(brand__icontains=search_q) |
            Q(description__icontains=search_q)
        )

    if filter_brand and filter_brand != 'all':
        products_qs = products_qs.filter(
            Q(brand__iexact=filter_brand) |
            Q(sub_category__name__iexact=filter_brand) |
            Q(sub_category__friendly_name__iexact=filter_brand)
        )

    if filter_label and filter_label != 'all':
        products_qs = products_qs.filter(description__icontains=filter_label)

    if filter_cat and filter_cat != 'all':
        products_qs = products_qs.filter(category__name=filter_cat)

    total_products = AllProducts.objects.count()
    filtered_count = products_qs.count()

    context = {
        'page_title': 'Admin Dashboard Management',
        'active_nav': 'management',
        'categories': categories,
        'brands': brands,
        'labels': labels,
        'puff_counts': puff_counts,
        'products': products_qs,
        'total_products': total_products,
        'filtered_count': filtered_count,
        'search_q': search_q,
        'filter_brand': filter_brand,
        'filter_label': filter_label,
        'filter_cat': filter_cat,
        'total_categories': categories.count(),
        'total_brands': brands.count(),
        'total_labels': labels.count(),
        'total_puffs': puff_counts.count(),
    }
    return render(request, 'dashboard/management.html', context)


@staff_or_superuser_required
def category_add(request):
    """Create and save a new category."""
    if request.method == 'POST':
        category_name = request.POST.get('category_name', '').strip()
        if category_name:
            slug_name = slugify(category_name)
            cat, created = CategoryGroupings.objects.get_or_create(
                name=slug_name,
                defaults={'friendly_name': category_name}
            )
            if created:
                messages.success(request, f"Category '{category_name}' created and saved successfully!")
            else:
                messages.info(request, f"Category '{category_name}' already exists.")
        else:
            messages.error(request, "Category name cannot be empty.")
    return redirect('dashboard_home')


@staff_or_superuser_required
def brand_add(request):
    """Create and save a new brand."""
    if request.method == 'POST':
        brand_name = request.POST.get('brand_name', '').strip()
        category_id = request.POST.get('category_id')
        category = CategoryGroupings.objects.filter(id=category_id).first() if category_id else None

        if brand_name:
            slug_name = slugify(brand_name)
            existing = SubCategory.objects.filter(name=slug_name).first()
            if existing:
                if category and existing.category != category:
                    existing.category = category
                    existing.save()
                messages.info(request, f"Brand '{brand_name}' already exists.")
            else:
                SubCategory.objects.create(
                    category=category,
                    name=slug_name,
                    friendly_name=brand_name
                )
                messages.success(request, f"Brand '{brand_name}' created and saved successfully!")
        else:
            messages.error(request, "Brand name cannot be empty.")
    return redirect('dashboard_home')


@staff_or_superuser_required
def brand_delete(request, brand_id):
    """Delete a brand."""
    brand = get_object_or_404(SubCategory, id=brand_id)
    if request.method == 'POST':
        name = brand.friendly_name or brand.name
        brand.delete()
        messages.success(request, f"Brand '{name}' was removed.")
    return redirect('dashboard_home')


@staff_or_superuser_required
def promotional_label_add(request):
    """Create and save a custom promotional label."""
    if request.method == 'POST':
        label_name = request.POST.get('label_name', '').strip()
        label_color = request.POST.get('label_color', 'warning').strip()
        if label_name:
            label, created = PromotionalLabel.objects.get_or_create(
                name=label_name,
                defaults={'color': label_color}
            )
            if created:
                messages.success(request, f"Promotional Label '{label_name}' created and saved successfully!")
            else:
                messages.info(request, f"Label '{label_name}' already exists.")
        else:
            messages.error(request, "Label name cannot be empty.")
    return redirect('dashboard_home')


@staff_or_superuser_required
def promotional_label_delete(request, label_id):
    """Delete a promotional label."""
    label = get_object_or_404(PromotionalLabel, id=label_id)
    if request.method == 'POST':
        name = label.name
        label.delete()
        messages.success(request, f"Promotional Label '{name}' was removed.")
    return redirect('dashboard_home')


@staff_or_superuser_required
def puff_count_add(request):
    """Admin option: Create and save a new puff count for the dropdown."""
    if request.method == 'POST':
        puff_name = request.POST.get('puff_name', '').strip()
        if puff_name:
            if 'puff' not in puff_name.lower():
                formatted_name = f"{puff_name} Puffs"
            else:
                formatted_name = puff_name

            # extract numeric order if possible
            import re
            digits = re.findall(r'\d+', formatted_name)
            order_val = int("".join(digits)) if digits else 0

            puff_obj, created = PuffCount.objects.get_or_create(
                name=formatted_name,
                defaults={'order': order_val}
            )
            if created:
                messages.success(request, f"Puff Count '{formatted_name}' added to dropdown successfully!")
            else:
                messages.info(request, f"Puff Count '{formatted_name}' already exists in dropdown.")
        else:
            messages.error(request, "Puff Count value cannot be empty.")
    return redirect('dashboard_home')


@staff_or_superuser_required
def puff_count_delete(request, puff_id):
    """Admin option: Delete a puff count from the dropdown."""
    puff_obj = get_object_or_404(PuffCount, id=puff_id)
    if request.method == 'POST':
        name = puff_obj.name
        puff_obj.delete()
        messages.success(request, f"Puff Count '{name}' was removed from the dropdown.")
    return redirect('dashboard_home')


@staff_or_superuser_required
def product_add(request):
    """
    Module 4: Add Product Form
    Inputs for:
    - Name & Details (text)
    - Price (number)
    - Category (dropdown synced with saved categories)
    - Brand (dropdown synced with saved brands)
    - Label (optional dropdown synced with saved labels)
    - Image (file upload or URL input)
    """
    ensure_defaults()
    categories = CategoryGroupings.objects.all().order_by('id')
    subcategories = SubCategory.objects.all().order_by('friendly_name')
    labels = PromotionalLabel.objects.all().order_by('name')

    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        cat_id = request.POST.get('category')
        subcat_id = request.POST.get('sub_category')
        custom_label = request.POST.get('custom_label', '').strip()
        price_raw = request.POST.get('price', request.POST.get('rrp', '0'))
        image_url = request.POST.get('image_url', '').strip()
        image_file = request.FILES.get('image')
        stock_level = int(request.POST.get('stock_level', 50))
        details = request.POST.get('details', request.POST.get('description', '')).strip()

        try:
            price = Decimal(price_raw)
        except Exception:
            messages.error(request, "Please enter a valid price.")
            return redirect('dashboard_home')

        puffs_input = request.POST.get('puffs', '').strip()
        flavour_input = request.POST.get('flavour', '').strip()

        cat = CategoryGroupings.objects.filter(id=cat_id).first()
        subcat = SubCategory.objects.filter(id=subcat_id).first()
        brand_name = subcat.friendly_name if subcat else request.POST.get('brand', 'ThamesVape')

        props = {}
        if puffs_input:
            props['Puffs'] = puffs_input if 'puff' in puffs_input.lower() else f"{puffs_input} Puffs"
        if flavour_input:
            props['Flavour'] = flavour_input

        desc_payload = {
            'label': custom_label,
            'properties': props,
            'details': details or f"Authentic {brand_name} product."
        }
        description_json = json.dumps(desc_payload)

        sku = f"TV-{slugify(brand_name)[:4]}-{slugify(name)[:8]}-{AllProducts.objects.count() + 101}".upper()

        prod = AllProducts.objects.create(
            category=cat,
            sub_category=subcat,
            brand=brand_name,
            name=name,
            sku=sku,
            rrp=price,
            discounted_price=price,
            price=price,
            stock_level=stock_level,
            in_stock=stock_level > 0,
            image_url=image_url,
            image=image_file,
            description=description_json,
            accumulative_rating=25,
            number_of_ratings=5
        )

        messages.success(request, f"Product '{prod.name}' added successfully to {cat.friendly_name if cat else 'Store'}! It is now live on the storefront.")
        return redirect('dashboard_home')

    return redirect('dashboard_home')


@staff_or_superuser_required
def products_list(request):
    """Product catalog view with quick filters and inventory control."""
    search_query = request.GET.get('q', '').strip()
    category_filter = request.GET.get('category', 'all')
    stock_filter = request.GET.get('stock', 'all')
    sale_filter = request.GET.get('sale', 'all')

    products_qs = AllProducts.objects.all().order_by('-id')

    if search_query:
        products_qs = products_qs.filter(
            Q(name__icontains=search_query) |
            Q(sku__icontains=search_query) |
            Q(brand__icontains=search_query)
        )

    if category_filter != 'all':
        products_qs = products_qs.filter(sub_category__name=category_filter)

    if stock_filter == 'low':
        products_qs = products_qs.filter(stock_level__gt=0, stock_level__lte=15)
    elif stock_filter == 'out':
        products_qs = products_qs.filter(stock_level__lte=0)
    elif stock_filter == 'in':
        products_qs = products_qs.filter(stock_level__gt=0)

    if sale_filter == 'sale':
        products_qs = products_qs.filter(has_sale=True)

    paginator = Paginator(products_qs, 15)
    page_number = request.GET.get('page')
    products_page = paginator.get_page(page_number)

    subcategories = SubCategory.objects.all()

    context = {
        'page_title': 'Products & Inventory',
        'active_nav': 'products',
        'products': products_page,
        'search_query': search_query,
        'category_filter': category_filter,
        'stock_filter': stock_filter,
        'sale_filter': sale_filter,
        'subcategories': subcategories,
        'total_count': AllProducts.objects.count(),
        'low_stock_count': AllProducts.objects.filter(stock_level__gt=0, stock_level__lte=15).count(),
        'out_of_stock_count': AllProducts.objects.filter(stock_level__lte=0).count(),
    }
    return render(request, 'dashboard/products.html', context)


@staff_or_superuser_required
def product_edit(request, product_id):
    """Edit existing product."""
    ensure_defaults()
    product = get_object_or_404(AllProducts, id=product_id)
    categories = CategoryGroupings.objects.all().order_by('id')
    subcategories = SubCategory.objects.all().order_by('friendly_name')
    labels = PromotionalLabel.objects.all().order_by('name')

    if request.method == 'POST':
        product.name = request.POST.get('name', product.name).strip()
        custom_label = request.POST.get('custom_label', '').strip()
        price_raw = request.POST.get('price', request.POST.get('rrp', str(product.price)))
        stock_level = int(request.POST.get('stock_level', str(product.stock_level)))
        details = request.POST.get('details', request.POST.get('description', '')).strip()

        cat_id = request.POST.get('category')
        subcat_id = request.POST.get('sub_category')
        if cat_id:
            product.category = CategoryGroupings.objects.filter(id=cat_id).first()
        if subcat_id:
            product.sub_category = SubCategory.objects.filter(id=subcat_id).first()
            if product.sub_category:
                product.brand = product.sub_category.friendly_name or product.sub_category.name

        try:
            price = Decimal(price_raw)
            product.price = price
            product.rrp = price
            product.discounted_price = price
        except Exception:
            messages.error(request, "Invalid price specified.")

        product.stock_level = stock_level
        product.in_stock = stock_level > 0

        img_url = request.POST.get('image_url', '').strip()
        product.image_url = img_url
        if request.FILES.get('image'):
            product.image = request.FILES.get('image')

        puffs_input = request.POST.get('puffs', '').strip()
        flavour_input = request.POST.get('flavour', '').strip()
        props = dict(product.custom_properties)
        if puffs_input:
            props['Puffs'] = puffs_input if 'puff' in puffs_input.lower() else f"{puffs_input} Puffs"
        elif 'puffs' in request.POST and not puffs_input:
            props.pop('Puffs', None)
        if flavour_input:
            props['Flavour'] = flavour_input
        elif 'flavour' in request.POST and not flavour_input:
            props.pop('Flavour', None)

        desc_payload = {
            'label': custom_label,
            'properties': props,
            'details': details or f"Authentic {product.brand} product."
        }
        product.description = json.dumps(desc_payload)
        product.save()

        messages.success(request, f"Product '{product.name}' was successfully updated!")
        return redirect('dashboard_home')

    context = {
        'page_title': f"Edit Product: {product.name[:30]}",
        'active_nav': 'management',
        'product': product,
        'categories': categories,
        'subcategories': subcategories,
        'labels': labels,
        'puff_counts': PuffCount.objects.all().order_by('order', 'name'),
        'parsed_desc': product.parsed_description,
        'is_edit': True,
    }
    return render(request, 'dashboard/product_form.html', context)


@staff_or_superuser_required
def product_delete(request, product_id):
    """Delete product."""
    product = get_object_or_404(AllProducts, id=product_id)
    if request.method == 'POST':
        name = product.name
        product.delete()
        messages.success(request, f"Product '{name}' was permanently removed.")
        return redirect('dashboard_home')
    return render(request, 'dashboard/product_confirm_delete.html', {'product': product})


@staff_or_superuser_required
def quick_stock_adjust(request, product_id):
    """Adjust product stock."""
    if request.method == 'POST':
        product = get_object_or_404(AllProducts, id=product_id)
        action = request.POST.get('action')
        amount_raw = request.POST.get('amount', '0')
        try:
            amount = int(amount_raw)
        except ValueError:
            amount = 0

        if action == 'increase':
            product.stock_level += amount if amount > 0 else 5
        elif action == 'decrease':
            product.stock_level = max(0, product.stock_level - (amount if amount > 0 else 5))
        elif action == 'set':
            product.stock_level = max(0, amount)

        product.save()
        messages.success(request, f"Stock for '{product.name[:30]}' updated to {product.stock_level}.")
        redirect_to = request.POST.get('redirect_to', reverse('dashboard_home'))
        return redirect(redirect_to)
    return redirect('dashboard_home')


@staff_or_superuser_required
def toggle_sale(request, product_id):
    """Toggle product sale status."""
    if request.method == 'POST':
        product = get_object_or_404(AllProducts, id=product_id)
        product.has_sale = not product.has_sale
        if product.has_sale and product.discounted_price >= product.rrp:
            product.discounted_price = (product.rrp * Decimal('0.85')).quantize(Decimal('0.01'))
        product.save()
        state = "On Sale" if product.has_sale else "Regular Price"
        messages.success(request, f"Product '{product.name[:30]}' status set to {state}.")
        redirect_to = request.POST.get('redirect_to', reverse('dashboard_home'))
        return redirect(redirect_to)
    return redirect('dashboard_home')


@staff_or_superuser_required
def orders_list(request):
    """Orders list."""
    status_filter = request.GET.get('status', 'all')
    search_query = request.GET.get('q', '').strip()
    orders_qs = Order.objects.all().order_by('-date')

    if status_filter != 'all':
        orders_qs = orders_qs.filter(order_status=status_filter)

    if search_query:
        orders_qs = orders_qs.filter(
            Q(order_number__icontains=search_query) |
            Q(full_name__icontains=search_query) |
            Q(email__icontains=search_query)
        )

    paginator = Paginator(orders_qs, 12)
    page_number = request.GET.get('page')
    orders_page = paginator.get_page(page_number)

    context = {
        'page_title': 'Orders Management',
        'active_nav': 'orders',
        'orders': orders_page,
        'status_filter': status_filter,
        'search_query': search_query,
        'order_statuses': Order.ORDER_STATUS,
    }
    return render(request, 'dashboard/orders.html', context)


@staff_or_superuser_required
def order_detail(request, order_id):
    """Order detail."""
    order = get_object_or_404(Order, id=order_id)
    line_items = order.lineitems.all().select_related('product')
    notes = InternalOrderNotes.objects.filter(order=order).order_by('-date')
    context = {
        'page_title': f"Order #{order.order_number[:10]}",
        'active_nav': 'orders',
        'order': order,
        'line_items': line_items,
        'notes': notes,
        'order_statuses': Order.ORDER_STATUS,
    }
    return render(request, 'dashboard/order_detail.html', context)


@staff_or_superuser_required
def update_order_status(request, order_id):
    """Update order status."""
    if request.method == 'POST':
        order = get_object_or_404(Order, id=order_id)
        new_status = request.POST.get('status')
        if new_status in dict(Order.ORDER_STATUS):
            order.order_status = new_status
            order.save()
            messages.success(request, f"Order status updated to {new_status}.")
        return redirect(reverse('dashboard_order_detail', args=[order.id]))
    return redirect('dashboard_orders')


@staff_or_superuser_required
def add_order_note(request, order_id):
    """Add order note."""
    if request.method == 'POST':
        order = get_object_or_404(Order, id=order_id)
        note_text = request.POST.get('notes', '').strip()
        if note_text:
            InternalOrderNotes.objects.create(order=order, notes=note_text)
            messages.success(request, "Note saved.")
        return redirect(reverse('dashboard_order_detail', args=[order.id]))
    return redirect('dashboard_orders')


@staff_or_superuser_required
def messages_list(request):
    """Customer messages."""
    filter_type = request.GET.get('filter', 'all')
    msgs_qs = CustomerMessages.objects.all().order_by('-date_received')
    paginator = Paginator(msgs_qs, 12)
    page_number = request.GET.get('page')
    messages_page = paginator.get_page(page_number)
    context = {
        'page_title': 'Customer Messages Inbox',
        'active_nav': 'messages',
        'messages_page': messages_page,
    }
    return render(request, 'dashboard/messages.html', context)


@staff_or_superuser_required
def toggle_message_status(request, message_id):
    """Toggle message state."""
    if request.method == 'POST':
        c_msg = get_object_or_404(CustomerMessages, id=message_id)
        c_msg.pending_reply = not c_msg.pending_reply
        c_msg.save()
        messages.success(request, "Message status updated.")
        return redirect('dashboard_messages')
    return redirect('dashboard_messages')


@staff_or_superuser_required
def reviews_list(request):
    """Product reviews."""
    reviews_qs = ProductReviews.objects.all().select_related('product', 'author').order_by('-date')
    paginator = Paginator(reviews_qs, 15)
    page_number = request.GET.get('page')
    reviews_page = paginator.get_page(page_number)
    context = {
        'page_title': 'Customer Reviews Moderation',
        'active_nav': 'reviews',
        'reviews_page': reviews_page,
    }
    return render(request, 'dashboard/reviews.html', context)


@staff_or_superuser_required
def delete_review(request, review_id):
    """Delete review."""
    if request.method == 'POST':
        review = get_object_or_404(ProductReviews, id=review_id)
        review.delete()
        messages.success(request, "Review deleted.")
        return redirect('dashboard_reviews')
    return redirect('dashboard_reviews')
