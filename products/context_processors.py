from .models import AllProducts, SubCategory

def disposables_navigation(request):
    """
    Context processor to supply the Disposables hierarchy with representative images:
    Brand (image) -> Puff Count (image) -> Products (Flavours with images)
    across all storefront pages.
    """
    disposables_prods = AllProducts.objects.filter(
        category__name='disposables'
    ).select_related('sub_category')

    disposables_tree = {}
    for p in disposables_prods:
        b_name = p.brand or (p.sub_category.friendly_name if p.sub_category else 'Other Brand')
        puffs_label = p.puffs_count or 'Standard Puffs'
        disposables_tree.setdefault(b_name, {}).setdefault(puffs_label, []).append(p)

    # Attach representative image for each Brand and each Puff group
    tree_with_images = {}
    for b_name, puffs_dict in disposables_tree.items():
        first_brand_img = ''
        puffs_with_meta = {}
        for puff_label, prods in puffs_dict.items():
            first_puff_img = prods[0].effective_image if prods else ''
            if not first_brand_img and first_puff_img:
                first_brand_img = first_puff_img
            puffs_with_meta[puff_label] = {
                'image': first_puff_img,
                'products': prods,
                'count': len(prods)
            }
        tree_with_images[b_name] = {
            'image': first_brand_img,
            'puffs': puffs_with_meta,
            'total_count': sum(pm['count'] for pm in puffs_with_meta.values())
        }

    return {
        'nav_disposables_tree': disposables_tree,
        'nav_disp_hierarchy': tree_with_images
    }
