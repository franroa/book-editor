import os
import re

base_name = "Gemini_Generated_Image_vnukg6vnukg6vnuk"
images_dir = "images"
# Mapping: (1) → page01, (2) → page02, ... no number → cover
# Also handle back_cover.tif which already exists
files = sorted(
    os.listdir(images_dir),
    key=lambda x: (
        # Sort by: first the base (no number), then by number
        0 if x == f"{base_name}.png" else 1,
        int(re.search(r"\((\d+)\)", x).group(1)) if re.search(r"\((\d+)\)", x) else 0,
    ),
)
# First rename all existing .tif to .tif.old to avoid conflicts
for f in os.listdir(images_dir):
    if f.endswith(".tif"):
        os.rename(os.path.join(images_dir, f), os.path.join(images_dir, f + ".old"))
# Now rename PNG files
for f in files:
    if f.startswith(base_name) and f.endswith(".png"):
        # Determine target name
        if f == f"{base_name}.png":
            target = "cover.tif"
        else:
            match = re.search(r"\((\d+)\)", f)
            if match:
                num = int(match.group(1))
                if num <= 27:
                    target = f"page{num:02d}.tif"
                else:
                    # Skip or handle differently
                    print(f"Skipping {f} - number {num} > 27")
                    continue
            else:
                continue

        src = os.path.join(images_dir, f)
        dst = os.path.join(images_dir, target)
        os.rename(src, dst)
        print(f"{f} → {target}")
print("Done!")
