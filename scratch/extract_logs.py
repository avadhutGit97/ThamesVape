import zipfile, sys, os
zip_path = r'C:\Users\HP\Vape-Store\ThamesVapeLogs\joblogs2.zip'
if not os.path.exists(zip_path):
    print('zip not found')
    sys.exit(1)
with zipfile.ZipFile(zip_path, 'r') as z:
    print('File list:')
    for name in z.namelist():
        print(name)
        # extract to temp dir
        z.extract(name, r'C:\Users\HP\Vape-Store\ThamesVapeLogs\extracted')
print('Done')
