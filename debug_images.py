"""
Debug script to identify where labeled images are coming from
"""

import os
import glob
from datetime import datetime

def list_all_images():
    """List all image files in current directory with timestamps"""
    print("\n" + "="*70)
    print("ALL IMAGES IN CURRENT DIRECTORY")
    print("="*70)
    
    image_extensions = ['.jpg', '.jpeg', '.png', '.bmp', '.tif', '.tiff']
    
    all_images = []
    for ext in image_extensions:
        all_images.extend(glob.glob(f"*{ext}"))
    
    if not all_images:
        print("No images found")
        return
    
    for img in sorted(all_images):
        size = os.path.getsize(img)
        modified = datetime.fromtimestamp(os.path.getmtime(img))
        print(f"  {img:50s} | {size:>10,} bytes | {modified}")
    
    print("="*70)


def check_labeled_images():
    """Check if any images have labels (by checking file size patterns)"""
    print("\n" + "="*70)
    print("CHECKING FOR YOLO LABELED IMAGES")
    print("="*70)
    
    segmented = glob.glob("*_segmented.jpg")
    detected = glob.glob("*_detected.jpg")
    
    print(f"\nFound {len(segmented)} segmented images:")
    for img in segmented:
        print(f"  ❓ {img}")
        print(f"     Size: {os.path.getsize(img):,} bytes")
        print(f"     Modified: {datetime.fromtimestamp(os.path.getmtime(img))}")
    
    print(f"\nFound {len(detected)} detected images:")
    for img in detected:
        print(f"  ❓ {img}")
        print(f"     Size: {os.path.getsize(img):,} bytes")
        print(f"     Modified: {datetime.fromtimestamp(os.path.getmtime(img))}")
    
    if not segmented and not detected:
        print("  ✅ No _segmented or _detected images found!")
    
    print("="*70)


def trace_image_creation():
    """Monitor which process creates images"""
    print("\n" + "="*70)
    print("IMAGE CREATION TRACE")
    print("="*70)
    print("\nThis will help identify what's creating labeled images.")
    print("\nSteps to debug:")
    print("  1. Delete all existing *_segmented.jpg and *_detected.jpg files")
    print("  2. Run your Flask app and upload ONE image")
    print("  3. Run this script again immediately after upload")
    print("  4. Check which images appeared and their timestamps")
    print("\nCommands:")
    print("  # Delete old images (Windows)")
    print("  del *_segmented.jpg *_detected.jpg")
    print("\n  # Delete old images (Linux/Mac)")
    print("  rm *_segmented.jpg *_detected.jpg")
    print("\n  # Run Flask app")
    print("  python app.py")
    print("\n  # After upload, run this debug script")
    print("  python debug_images.py")
    print("="*70)


def check_inference_file():
    """Check inference_multi_image.py for keep_plot usage"""
    print("\n" + "="*70)
    print("CHECKING INFERENCE CODE")
    print("="*70)
    
    if not os.path.exists("inference_multi_image.py"):
        print("inference_multi_image.py not found!")
        return
    
    with open("inference_multi_image.py", "r", encoding="utf-8") as f:
        content = f.read()
        lines = content.split("\n")
    
    print("\nSearching for 'keep_plot' usage...\n")
    
    for i, line in enumerate(lines, 1):
        if "keep_plot" in line.lower():
            print(f"  Line {i:4d}: {line}")
    
    print("\nSearching for '.plot()' calls...\n")
    
    for i, line in enumerate(lines, 1):
        if ".plot()" in line:
            print(f"  Line {i:4d}: {line}")
    
    print("\nSearching for 'cv2.imwrite' calls...\n")
    
    for i, line in enumerate(lines, 1):
        if "cv2.imwrite" in line:
            print(f"  Line {i:4d}: {line}")
    
    print("="*70)


def main():
    print("\n🔍 FLOORPLAN IMAGE DEBUG TOOL")
    
    list_all_images()
    check_labeled_images()
    check_inference_file()
    trace_image_creation()
    
    print("\n💡 RECOMMENDATIONS:")
    print("="*70)
    print("\n1. If you see _segmented.jpg or _detected.jpg files with recent timestamps:")
    print("   → They're being created by YOLO's .plot() method")
    print("   → Solution: Verify keep_plot=False in app.py upload function")
    print("\n2. If the files are OLD (not recently modified):")
    print("   → Your browser might be caching the old labeled images")
    print("   → Solution: Hard refresh (Ctrl+Shift+R) or clear browser cache")
    print("\n3. To test if Flask is creating clean images:")
    print("   → Delete all *_segmented.jpg and *_detected.jpg files")
    print("   → Upload a new image via Flask")
    print("   → Check the newly created files - they should have NO labels")
    print("\n4. If new images still have labels:")
    print("   → Check that generate_clean_visualizations() is being called")
    print("   → Add print statements to verify the function executes")
    print("   → Check for errors in Flask console")
    print("\n5. Quick test command:")
    print("   del *_segmented.jpg *_detected.jpg && python app.py")
    print("   (Deletes old images and starts Flask - upload test image)")
    
    print("="*70 + "\n")


if __name__ == "__main__":
    main()