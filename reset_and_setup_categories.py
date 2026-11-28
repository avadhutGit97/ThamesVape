import os
import django
import json
from decimal import Decimal

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'vapeshop.settings')
django.setup()

from django.db import connection
from products.models import (
    AllProducts, CategoryGroupings, SubCategory,
    DisposableVapes, VapeJuice, Mods, Tanks,
    PreBuiltCoils, Batteries, Accessories
)
from checkout.models import OrderLineItem, Order, InternalOrderNotes
from reviews.models import ProductReviews

print("1. Removing existing reviews, line items, orders, and products...")
with connection.cursor() as cursor:
    cursor.execute("PRAGMA foreign_keys = OFF;")
    ProductReviews.objects.all().delete()
    InternalOrderNotes.objects.all().delete()
    OrderLineItem.objects.all().delete()
    Order.objects.all().delete()
    
    # Delete child polymorphic tables
    DisposableVapes.objects.all().delete()
    VapeJuice.objects.all().delete()
    Mods.objects.all().delete()
    Tanks.objects.all().delete()
    PreBuiltCoils.objects.all().delete()
    Batteries.objects.all().delete()
    Accessories.objects.all().delete()
    AllProducts.objects.all().delete()
    SubCategory.objects.all().delete()
    CategoryGroupings.objects.all().delete()
    cursor.execute("PRAGMA foreign_keys = ON;")

print("2. Creating the 5 required categories...")
CATEGORIES = [
    ('disposables', 'Disposables'),
    ('pods', 'Pods'),
    ('juice', 'Juice'),
    ('devices', 'Devices'),
    ('other', 'Other'),
]

cat_map = {}
for code, friendly in CATEGORIES:
    cat = CategoryGroupings.objects.create(name=code, friendly_name=friendly)
    cat_map[code] = cat
    print(f"   Created category: {friendly}")

print("3. Creating initial brands under Disposables...")
BRANDS = [
    ('orbito', 'Orbito'),
    ('flavour_beast', 'Flavour Beast'),
    ('stlth_geek_bar', 'STLTH Geek Bar'),
]

brand_map = {}
for code, friendly in BRANDS:
    subcat = SubCategory.objects.create(name=code, friendly_name=friendly, category=cat_map['disposables'])
    brand_map[code] = subcat
    print(f"   Created brand: {friendly} under Disposables")

print("4. Adding sample initial products with name, price, image, label, and properties...")
sample_products = [
    {
        'category': cat_map['disposables'],
        'sub_category': brand_map['orbito'],
        'brand': 'Orbito',
        'name': 'Orbito Lumo AI 120K - Watermelon Strawberry',
        'price': Decimal('23.95'),
        'image_url': 'https://cdn.shopify.com/s/files/1/0526/7786/9747/files/OrbitoE-Liquid60mLSalts-WatermelonStrawberry.png?v=1790865599',
        'sku': 'ORB-LUMO-WM-SB',
        'stock_level': 50,
        'label': 'BESTSELLER',
        'properties': {
            'Flavour': 'Watermelon Strawberry',
            'Puffs': '120,000 Puffs',
            'E-Liquid': '30mL',
            'Nicotine': '20mg/mL Salt Nic',
            'Battery': '850mAh Type-C Rechargeable'
        }
    },
    {
        'category': cat_map['disposables'],
        'sub_category': brand_map['orbito'],
        'brand': 'Orbito',
        'name': 'Orbito Lumo AI 120K - Cool Mint',
        'price': Decimal('23.95'),
        'image_url': 'https://cdn.shopify.com/s/files/1/0526/7786/9747/files/OrbitoE-Liquid60mLSalts-XMint.png?v=1790865751',
        'sku': 'ORB-LUMO-MINT',
        'stock_level': 40,
        'label': 'POPULAR',
        'properties': {
            'Flavour': 'Cool Mint',
            'Puffs': '120,000 Puffs',
            'E-Liquid': '30mL',
            'Nicotine': '20mg/mL Salt Nic',
            'Battery': '850mAh Type-C Rechargeable'
        }
    },
    {
        'category': cat_map['disposables'],
        'sub_category': brand_map['flavour_beast'],
        'brand': 'Flavour Beast',
        'name': 'Flavour Beast SIX 6mL - Bussin Banana',
        'price': Decimal('15.95'),
        'image_url': 'https://cdn.shopify.com/s/files/1/0526/7786/9747/files/FlavourBeast_Six-BussinBanana.png?v=1791297903',
        'sku': 'FB-SIX-BANANA',
        'stock_level': 60,
        'label': 'HOT',
        'properties': {
            'Flavour': 'Bussin Banana',
            'Puffs': '6,000 Puffs',
            'E-Liquid': '6mL',
            'Nicotine': '20mg/mL',
            'Airflow': 'Adjustable'
        }
    },
    {
        'category': cat_map['disposables'],
        'sub_category': brand_map['flavour_beast'],
        'brand': 'Flavour Beast',
        'name': 'Flavour Beast CAPSL AFX30 - Bomb Blue Razz',
        'price': Decimal('34.95'),
        'image_url': 'https://cdn.shopify.com/s/files/1/0526/7786/9747/files/Flavour-beast-capsl_bombbluerazz.webp?v=1790966005',
        'sku': 'FB-CAPSL-BLUERAZZ',
        'stock_level': 35,
        'label': 'NEW',
        'properties': {
            'Flavour': 'Bomb Blue Razz',
            'Puffs': '30,000 Puffs',
            'E-Liquid': '30mL',
            'Nicotine': '20mg/mL',
            'Screen': 'Smart LED Indicator'
        }
    },
    {
        'category': cat_map['disposables'],
        'sub_category': brand_map['stlth_geek_bar'],
        'brand': 'STLTH Geek Bar',
        'name': 'STLTH X Geek Bar 30mL - Blue Razz Ice',
        'price': Decimal('33.95'),
        'image_url': 'https://cdn.shopify.com/s/files/1/0526/7786/9747/files/STLTH-ECO-MINI-DISPOSABLE-BLUE-RAZZ-ICE.webp?v=1780696063',
        'sku': 'STLTH-GB-BLUERAZZ',
        'stock_level': 45,
        'label': 'TOP RATED',
        'properties': {
            'Flavour': 'Blue Razz Ice',
            'Puffs': '25,000 Puffs',
            'E-Liquid': '30mL',
            'Nicotine': '20mg/mL',
            'Coil': 'Dual Mesh Firing'
        }
    },
    {
        'category': cat_map['disposables'],
        'sub_category': brand_map['stlth_geek_bar'],
        'brand': 'STLTH Geek Bar',
        'name': 'STLTH X Geek Bar 30mL - Juicy Peach',
        'price': Decimal('33.95'),
        'image_url': 'https://cdn.shopify.com/s/files/1/0526/7786/9747/files/STLTH-ECO-MINI-DISPOSABLE-JUICY-PEACH.webp?v=1780696078',
        'sku': 'STLTH-GB-PEACH',
        'stock_level': 40,
        'label': 'POPULAR',
        'properties': {
            'Flavour': 'Juicy Peach',
            'Puffs': '25,000 Puffs',
            'E-Liquid': '30mL',
            'Nicotine': '20mg/mL',
            'Coil': 'Dual Mesh Firing'
        }
    }
]

for pdata in sample_products:
    desc_json = json.dumps({
        'label': pdata['label'],
        'properties': pdata['properties'],
        'details': f"Authentic {pdata['brand']} product with premium quality and verified performance."
    })
    
    prod = AllProducts.objects.create(
        category=pdata['category'],
        sub_category=pdata['sub_category'],
        brand=pdata['brand'],
        name=pdata['name'],
        price=pdata['price'],
        rrp=pdata['price'],
        discounted_price=pdata['price'],
        sku=pdata['sku'],
        stock_level=pdata['stock_level'],
        in_stock=True,
        image_url=pdata['image_url'],
        description=desc_json,
        accumulative_rating=25,
        number_of_ratings=5
    )
    print(f"   Created product: {prod.name} (${prod.price})")

print("Reset complete! Current counts:")
print("Categories:", CategoryGroupings.objects.count())
print("Brands (SubCategories):", SubCategory.objects.count())
print("Products:", AllProducts.objects.count())
