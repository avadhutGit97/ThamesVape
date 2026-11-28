import os
import django
from decimal import Decimal

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'vapeshop.settings')
django.setup()

from django.contrib.auth.models import User
from products.models import AllProducts
from checkout.models import Order, OrderLineItem
from contact_form.models import CustomerMessages
from reviews.models import ProductReviews

user = User.objects.first()

# 1. Create a few orders if none exist
if Order.objects.count() == 0:
    products = list(AllProducts.objects.all()[:10])
    
    orders_info = [
        {
            'full_name': 'Alexander Wright',
            'email': 'alex.wright@example.com',
            'phone_number': '+1 416-555-0192',
            'country': 'CA',
            'town_or_city': 'Toronto',
            'street_address1': '450 Bay Street',
            'postcode': 'M5H 2R2',
            'status': 'Processing',
            'items': [(products[0], 2), (products[4], 1)]
        },
        {
            'full_name': 'Sophie Martin',
            'email': 'smartin@example.com',
            'phone_number': '+1 514-555-0144',
            'country': 'CA',
            'town_or_city': 'Montreal',
            'street_address1': '1280 Rue Sainte-Catherine',
            'postcode': 'H3G 1P1',
            'status': 'Dispatched',
            'items': [(products[2], 1), (products[5], 3)]
        },
        {
            'full_name': 'Liam Tremblay',
            'email': 'liam.t@example.com',
            'phone_number': '+1 604-555-0188',
            'country': 'CA',
            'town_or_city': 'Vancouver',
            'street_address1': '777 Robson Street',
            'postcode': 'V6Z 1A1',
            'status': 'Received',
            'items': [(products[1], 1), (products[3], 2), (products[6], 1)]
        },
        {
            'full_name': 'Emily Davis',
            'email': 'emily.d@example.com',
            'phone_number': '+1 403-555-0123',
            'country': 'CA',
            'town_or_city': 'Calgary',
            'street_address1': '820 8th Avenue SW',
            'postcode': 'T2P 1H5',
            'status': 'Dispatched',
            'items': [(products[7], 2)]
        },
    ]

    for o_data in orders_info:
        order = Order(
            full_name=o_data['full_name'],
            email=o_data['email'],
            phone_number=o_data['phone_number'],
            country=o_data['country'],
            town_or_city=o_data['town_or_city'],
            street_address1=o_data['street_address1'],
            postcode=o_data['postcode'],
            order_status=o_data['status'],
            shipping_method='Standard',
            shipping_cost=Decimal('5.99'),
            original_cart='{"items": []}',
        )
        order.save()

        for prod, qty in o_data['items']:
            line = OrderLineItem(
                order=order,
                product=prod,
                quantity=qty,
                lineitem_total=prod.price * qty
            )
            line.save()

        order.update_total()
        print(f"Created order #{order.order_number} for {order.full_name} (${order.grand_total})")

# 2. Create customer messages
if CustomerMessages.objects.count() == 0:
    messages_data = [
        {
            'name': 'David Miller',
            'email': 'david.m@example.com',
            'subject': 'Inquiry about Geek Bar restock',
            'message': 'Hi, are you getting more flavors of the Geek Bar Skyview 25k in stock soon? Looking for Watermelon Ice specifically.',
            'pending_reply': True,
            'marked_as_done': False,
        },
        {
            'name': 'Rachel Green',
            'email': 'rachel.g@example.com',
            'subject': 'Shipping question to Alberta',
            'message': 'Hello CanVape team, how fast is standard delivery to Calgary? Need an order before the weekend if possible.',
            'pending_reply': False,
            'marked_as_done': True,
        },
        {
            'name': 'Michael Chang',
            'email': 'mchang@example.com',
            'subject': 'Recommendation for high-VG tanks',
            'message': 'Looking for a solid sub-ohm tank that handles 70/30 juices without leaking. Would love your advice.',
            'pending_reply': True,
            'marked_as_done': False,
        }
    ]
    for m in messages_data:
        CustomerMessages.objects.create(**m)
    print("Created demo customer messages.")

# 3. Create reviews for top products
if ProductReviews.objects.count() == 0 and user:
    prods = AllProducts.objects.all()[:5]
    reviews_data = [
        ("Incredible flavor and longevity", "This disposable lasts forever! The display screen is super crisp and battery charging is lightning fast.", 5),
        ("Best salt nic I've tried this year", "Super smooth throat hit and intense fruit flavor. Will definitely buy in bulk next order.", 5),
        ("Solid build quality", "Very sturdy build, great vapor production, exactly as advertised on CanVape.", 4),
    ]
    for i, prod in enumerate(prods[:3]):
        title, content, rating = reviews_data[i]
        ProductReviews.objects.create(
            product=prod,
            author=user,
            title=title,
            content=content,
            rating=rating
        )
    print("Created demo product reviews.")

print("Demo data generation complete!")
