n=1
find images_aux -maxdepth 1 -name "*.png" -printf '%T+ %p\n' | sort | cut -d' ' -f2- | while read f; do
  python3 -c "from PIL import Image; img = Image.open('$f'); img.save('images/page$(printf '%02d' $n).tif', 'TIFF'); print('Created: images/page$(printf '%02d' $n).tif')"
  n=$((n + 1))
done
