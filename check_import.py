"""
Setup verification script for FloorPlan AI Assistant
Run this before starting the Flask app to verify everything is configured correctly
"""

import os
import sys

def check_python_version():
    """Check Python version"""
    version = sys.version_info
    if version.major >= 3 and version.minor >= 8:
        print(f"✓ Python {version.major}.{version.minor}.{version.micro} (OK)")
        return True
    else:
        print(f"✗ Python {version.major}.{version.minor}.{version.micro} (Requires 3.8+)")
        return False

def check_module(module_name, package_name=None):
    """Check if a Python module is installed"""
    if package_name is None:
        package_name = module_name
    
    try:
        __import__(module_name)
        print(f"✓ {package_name}")
        return True
    except ImportError:
        print(f"✗ {package_name} (Missing - install with: pip install {package_name})")
        return False

def check_file(filepath, description):
    """Check if a file exists"""
    if os.path.exists(filepath):
        print(f"✓ {description}: {filepath}")
        return True
    else:
        print(f"✗ {description}: {filepath} (Not found)")
        return False

def check_directory(dirpath, description):
    """Check if a directory exists, create if missing"""
    if os.path.exists(dirpath):
        print(f"✓ {description}: {dirpath}")
        return True
    else:
        try:
            os.makedirs(dirpath)
            print(f"✓ {description}: {dirpath} (Created)")
            return True
        except Exception as e:
            print(f"✗ {description}: {dirpath} (Error: {e})")
            return False

def main():
    print("="*70)
    print("FloorPlan AI Assistant - Setup Verification")
    print("="*70)
    
    all_checks = []
    
    # Python version
    print("\n1. Python Version:")
    all_checks.append(check_python_version())
    
    # Required Python packages
    print("\n2. Required Python Packages:")
    required_packages = [
        ('flask', 'flask'),
        ('cv2', 'opencv-python'),
        ('ultralytics', 'ultralytics'),
        ('shapely', 'shapely'),
        ('neo4j', 'neo4j'),
        ('langchain_ollama', 'langchain-ollama'),
    ]
    
    for module, package in required_packages:
        all_checks.append(check_module(module, package))
    
    # Project files
    print("\n3. Project Files:")
    project_files = [
        ('inference_multi_image.py', 'Inference script'),
        ('batch_aura_chatbot.py', 'Chatbot script'),
        ('app.py', 'Flask application'),
    ]
    
    for filepath, description in project_files:
        all_checks.append(check_file(filepath, description))
    
    # Model files
    print("\n4. YOLO Model Files:")
    model_files = [
        ('best7_Yolo_IS_model.pt', 'Segmentation model'),
        ('best2.pt', 'Detection model'),
    ]
    
    for filepath, description in model_files:
        all_checks.append(check_file(filepath, description))
    
    # Template and static directories
    print("\n5. Web Application Structure:")
    directories = [
        ('templates', 'Templates directory'),
        ('static', 'Static files directory'),
        ('uploads', 'Upload directory'),
        ('processed', 'Processed files directory'),
    ]
    
    for dirpath, description in directories:
        all_checks.append(check_directory(dirpath, description))
    
    # Check critical web files
    web_files = [
        ('templates/index.html', 'HTML template'),
        ('static/app.js', 'JavaScript file'),
    ]
    
    for filepath, description in web_files:
        all_checks.append(check_file(filepath, description))
    
    # Test imports
    print("\n6. Testing Module Imports:")
    try:
        from inference_multi_image import process_floorplan
        print("✓ inference_multi_image.process_floorplan")
        all_checks.append(True)
    except ImportError as e:
        print(f"✗ inference_multi_image.process_floorplan: {e}")
        all_checks.append(False)
    
    try:
        from batch_aura_chatbot import ask_question, db
        print("✓ batch_aura_chatbot.ask_question")
        print("✓ batch_aura_chatbot.db")
        all_checks.append(True)
    except ImportError as e:
        print(f"✗ batch_aura_chatbot: {e}")
        all_checks.append(False)
    
    # Check Neo4j connection (optional)
    print("\n7. Neo4j Connection (Optional Test):")
    try:
        from batch_aura_chatbot import db
        schema_info = db.get_schema_info()
        print(f"✓ Connected to Neo4j")
        print(f"  - FloorPlans: {schema_info.get('total_floorplans', 0)}")
        print(f"  - Rooms: {schema_info.get('total_rooms', 0)}")
        print(f"  - Symbols: {schema_info.get('total_symbols', 0)}")
        all_checks.append(True)
    except Exception as e:
        print(f"⚠ Neo4j connection test failed: {e}")
        print("  (This is OK if you haven't configured Neo4j yet)")
        # Don't fail on Neo4j connection issues
    
    # Summary
    print("\n" + "="*70)
    passed = sum(all_checks)
    total = len(all_checks)
    
    if passed == total:
        print(f"✓ ALL CHECKS PASSED ({passed}/{total})")
        print("\nYou're ready to run the application:")
        print("  python app.py")
    else:
        print(f"⚠ SOME CHECKS FAILED ({passed}/{total} passed)")
        print("\nPlease fix the issues above before running the application.")
        print("\nQuick fixes:")
        print("  - Install missing packages: pip install -r requirements.txt")
        print("  - Create missing directories manually")
        print("  - Verify model files are in the correct location")
        print("  - Check Neo4j credentials in batch_aura_chatbot.py")
    
    print("="*70)
    
    return passed == total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)