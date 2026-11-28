import os
import re
import sys
import json
import urllib.request
from decimal import Decimal
import django

# Setup Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'vapeshop.settings')
django.setup()

from django.utils.text import slugify
from products.models import (
    CategoryGroupings, SubCategory, AllProducts,
    DisposableVapes, VapeJuice, Mods, Tanks,
    PreBuiltCoils, Batteries, Accessories
)

MEDIA_PRODUCTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'media', 'products')
os.makedirs(MEDIA_PRODUCTS_DIR, exist_ok=True)

# 1. Setup Categories & SubCategories
categories_data = {
    'vaping_devices': 'Vaping Devices',
    'e_liquids': 'E-Liquids & Nic Salts',
    'tanks_and_coils': 'Tanks & Coils',
    'batteries_and_accessories': 'Batteries & Accessories',
}

subcategories_data = {
    'disposable': ('Disposable Vapes', 'vaping_devices'),
    'vapejuice': ('Nic Salts & E-Juice', 'e_liquids'),
    'mod': ('Mods & Kits', 'vaping_devices'),
    'tank': ('Vape Tanks', 'tanks_and_coils'),
    'coil': ('Coils & Atomizers', 'tanks_and_coils'),
    'battery': ('Batteries & Cases', 'batteries_and_accessories'),
    'accessory': ('Accessories & Chargers', 'batteries_and_accessories'),
}

category_objs = {}
for code, friendly in categories_data.items():
    cat, _ = CategoryGroupings.objects.get_or_create(
        name=code,
        defaults={'friendly_name': friendly}
    )
    if cat.friendly_name != friendly:
        cat.friendly_name = friendly
        cat.save()
    category_objs[code] = cat

subcategory_objs = {}
for code, (friendly, parent_cat) in subcategories_data.items():
    subcat, _ = SubCategory.objects.get_or_create(
        name=code,
        defaults={'friendly_name': friendly}
    )
    if subcat.friendly_name != friendly:
        subcat.friendly_name = friendly
        subcat.save()
    subcategory_objs[code] = subcat

print("Categories and subcategories initialized.")

EXCLUDE_KEYWORDS = [
    'cannabis', 'weed', 'marijuana', 'herb', 'bong', 'ash catcher',
    'dab', 'ashcatcher', 'pipe', 'replacement pod', 'refillable pod',
    'empty pod', 'pod replacement', 'pods 2 pack', 'pods 3 pack',
    'replacement pods', 'refillable pods'
]

def should_exclude(title, tags=None):
    text = (title + " " + " ".join(tags or [])).lower()
    for kw in EXCLUDE_KEYWORDS:
        if kw in text:
            return True
    return False

def clean_html(raw_html):
    if not raw_html:
        return ""
    cleanr = re.compile('<.*?>')
    cleantext = re.sub(cleanr, ' ', raw_html)
    return " ".join(cleantext.split())

def download_image(img_url, filename):
    if not img_url:
        return None
    try:
        # Strip scheme relative
        if img_url.startswith('//'):
            img_url = 'https:' + img_url
        dest_path = os.path.join(MEDIA_PRODUCTS_DIR, filename)
        req = urllib.request.Request(img_url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=12) as response:
            with open(dest_path, 'wb') as out_file:
                out_file.write(response.read())
        return f'products/{filename}'
    except Exception as e:
        print(f"Failed to download image {img_url}: {e}")
        return None

def fetch_json(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except Exception as e:
        print(f"Error fetching {url}: {e}")
        return {}

imported_count = 0

# Helper to import items
def import_items(products_list, model_cls, subcat_code, cat_code, custom_attrs=None, max_items=15):
    global imported_count
    added = 0
    for p in products_list:
        if added >= max_items:
            break
        title = p.get('title', '').strip()
        tags = p.get('tags', [])
        if should_exclude(title, tags):
            continue

        images = p.get('images', [])
        img_url = images[0]['src'] if images else ""
        variants = p.get('variants', [{}])
        first_variant = variants[0]
        raw_price = first_variant.get('price', '24.95')
        compare_price = first_variant.get('compare_at_price')
        
        try:
            price_val = Decimal(str(raw_price))
        except Exception:
            price_val = Decimal('19.99')

        is_clearance = '[clearance]' in title.lower() or 'clearance' in " ".join(tags).lower() or bool(compare_price and Decimal(str(compare_price)) > price_val)
        
        if is_clearance:
            has_sale = True
            discounted_price = price_val
            rrp = Decimal(str(compare_price)) if compare_price else (price_val * Decimal('1.25')).quantize(Decimal('0.01'))
        else:
            has_sale = False
            rrp = price_val
            discounted_price = price_val

        # Clean title
        clean_title = re.sub(r'\[Clearance\]|\*Valentines Special\*|\*\*Valentines Special\*\*', '', title, flags=re.IGNORECASE).strip()
        sku_val = f"CV-{p.get('id', imported_count + 100)}"

        # Check existing
        existing = AllProducts.objects.filter(sku=sku_val).first() or AllProducts.objects.filter(name=clean_title).first()
        if existing:
            continue

        # Download image
        img_ext = 'jpg'
        if '.png' in img_url.lower():
            img_ext = 'png'
        elif '.webp' in img_url.lower():
            img_ext = 'webp'
        img_filename = f"prod_{p.get('id')}_{slugify(clean_title)[:30]}.{img_ext}"
        saved_img_rel = download_image(img_url, img_filename)

        raw_desc = clean_html(p.get('body_html', ''))
        if len(raw_desc) < 20:
            raw_desc = f"Premium {clean_title} featuring advanced design, rich flavor performance and industry-leading reliability. 100% authentic CanVape stock."

        brand = p.get('vendor', 'CanVape')
        if not brand or brand == 'Canvape':
            # detect brand from title
            first_word = clean_title.split()[0]
            if first_word.lower() in ['geek', 'flavour', 'allo', 'apple', 'berry', 'envi', 'smok', 'voopoo', 'aspire', 'nitecore', 'stlh', 'stlth']:
                brand = first_word.capitalize()
            else:
                brand = 'CanVape'

        ratings_count = (p.get('id', 1) % 15) + 3
        rating_total = int(ratings_count * 4.8)

        base_fields = {
            'category': category_objs[cat_code],
            'sub_category': subcategory_objs[subcat_code],
            'sku': sku_val,
            'name': clean_title,
            'brand': brand,
            'description': raw_desc,
            'image_url': img_url,
            'image': saved_img_rel if saved_img_rel else None,
            'stock_level': 25 + (p.get('id', 1) % 50),
            'in_stock': True,
            'rrp': rrp,
            'has_sale': has_sale,
            'discounted_price': discounted_price,
            'accumulative_rating': rating_total,
            'number_of_ratings': ratings_count,
        }

        # Polymorphic fields
        poly_fields = {}
        if custom_attrs:
            poly_fields = custom_attrs(p, clean_title)

        all_fields = {**base_fields, **poly_fields}
        try:
            prod_instance = model_cls(**all_fields)
            prod_instance.save()
            added += 1
            imported_count += 1
            print(f"  + Added [{model_cls.__name__}]: {clean_title} (${price_val})")
        except Exception as e:
            print(f"  x Failed adding {clean_title}: {e}")

# 1. Disposables
print("\n--- Importing Disposables ---")
disp_json = fetch_json("https://www.canvape.com/collections/best-disposable-vape/products.json?limit=25")
def disp_attrs(p, title):
    # Detect puffs
    puffs = "15000 Puffs"
    m_puffs = re.search(r'(\d+k|\d+,\d+|\d+)\s*(puff|puffs)', title, re.IGNORECASE)
    if m_puffs:
        puffs = f"{m_puffs.group(1)} Puffs"
    
    # Liquid
    m_liq = re.search(r'(\d+mL|\d+ml)', title)
    liq = m_liq.group(1) if m_liq else "20mL"

    # Nicotine
    nic = '20'
    return {
        'battery_size': '800mAh Rechargeable USB-C',
        'max_puffs': puffs,
        'flavour': 'Multi-Flavor / Ice',
        'nicotine_strength': nic,
        'liquid_capacity': liq,
    }
import_items(disp_json.get('products', []), DisposableVapes, 'disposable', 'vaping_devices', disp_attrs, max_items=12)

# 2. E-Liquids / Salts
print("\n--- Importing Nic Salts & E-Liquids ---")
for coll in ['allo-e-liquid-salts', 'apple-drop-salts', 'berry-drop-salts']:
    salts_json = fetch_json(f"https://www.canvape.com/collections/{coll}/products.json?limit=10")
    def salts_attrs(p, title):
        flavour = title.split('-')[-1].strip() if '-' in title else "Fruit Blend"
        return {
            'flavour': flavour[:100],
            'nicotine_strength': '20',
            'size': '30',
            'pg_vg_ratio': '50/50',
        }
    import_items(salts_json.get('products', []), VapeJuice, 'vapejuice', 'e_liquids', salts_attrs, max_items=5)

# 3. Mods & Box Mods
print("\n--- Importing Mods ---")
# Fetch products matching mod
all_mods_json = fetch_json("https://www.canvape.com/products.json?limit=250&page=1")
mod_items = [p for p in all_mods_json.get('products', []) if 'mod' in p['title'].lower() and not should_exclude(p['title'], p.get('tags'))]
def mod_attrs(p, title):
    return {
        'colour': 'Matte Black / Gunmetal',
        'built_in_battery': False,
        'battery_size': 'Dual 18650 / Single 21700',
        'output': '80W - 200W Adjustable',
    }
import_items(mod_items, Mods, 'mod', 'vaping_devices', mod_attrs, max_items=4)

# 4. Tanks
print("\n--- Importing Tanks ---")
tank_items = [p for p in all_mods_json.get('products', []) if 'tank' in p['title'].lower() and not should_exclude(p['title'], p.get('tags'))]
def tank_attrs(p, title):
    return {
        'capacity': '5.5mL Bubble Glass',
        'tank_type': 'Sub-Ohm',
    }
import_items(tank_items, Tanks, 'tank', 'tanks_and_coils', tank_attrs, max_items=4)

# 5. Coils
print("\n--- Importing Coils ---")
coils_json = fetch_json("https://www.canvape.com/collections/coils/products.json?limit=10")
def coil_attrs(p, title):
    return {
        'coil_type': 'Mesh',
        'resistance': '0.15ohm / 0.2ohm / 0.4ohm',
        'quantity': 5,
    }
import_items(coils_json.get('products', []), PreBuiltCoils, 'coil', 'tanks_and_coils', coil_attrs, max_items=6)

# 6. Batteries & Battery Accessories
print("\n--- Importing Batteries ---")
bat_json = fetch_json("https://www.canvape.com/collections/battery-wraps-cases-accessories/products.json?limit=10")
def bat_attrs(p, title):
    btype = '18650'
    if '21700' in title:
        btype = '21700'
    elif '20700' in title:
        btype = '20700'
    return {
        'battery_type': btype,
        'capacity': '3000mAh',
        'discharge_rate': '30A Max Discharge',
    }
import_items(bat_json.get('products', []), Batteries, 'battery', 'batteries_and_accessories', bat_attrs, max_items=4)

# 7. Accessories & Chargers
print("\n--- Importing Chargers & Accessories ---")
chargers_json = fetch_json("https://www.canvape.com/collections/battery-chargers/products.json?limit=10")
def acc_attrs(p, title):
    return {
        'accessory_type': 'Chargers',
    }
import_items(chargers_json.get('products', []), Accessories, 'accessory', 'batteries_and_accessories', acc_attrs, max_items=4)

drip_json = fetch_json("https://www.canvape.com/collections/810-drip-tip/products.json?limit=10")
def drip_attrs(p, title):
    return {
        'accessory_type': 'Other',
    }
import_items(drip_json.get('products', []), Accessories, 'accessory', 'batteries_and_accessories', drip_attrs, max_items=4)

print(f"\n==========================================")
print(f"Total authentic CanVape products imported: {imported_count}")
print(f"Total products now in database: {AllProducts.objects.count()}")
print(f"==========================================")
