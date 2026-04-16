#!/usr/bin/env python3
"""
DEEPLUNG 3D - INSTALLATION & QUICKSTART VERIFICATION
This file provides a complete checklist for getting started.
Run this to verify your environment is set up correctly.
"""

import os
import sys
from pathlib import Path

def print_header(text):
    """Print formatted header."""
    print("\n" + "="*70)
    print(f"  {text}")
    print("="*70)

def print_section(text):
    """Print section header."""
    print(f"\n{'─'*70}")
    print(f"  {text}")
    print(f"{'─'*70}")

def check_environment():
    """Verify Python environment."""
    print_header("🔍 ENVIRONMENT CHECK")
    
    print(f"\n✓ Python Version: {sys.version}")
    print(f"✓ Platform: {sys.platform}")
    print(f"✓ Working Directory: {os.getcwd()}")
    
    # Check for required files
    print_section("📁 Required Project Files")
    
    required_files = [
        'app.py',
        'model.py',
        'preprocessing.py',
        'explainability.py',
        'utils.py',
        'requirements.txt',
        'README.md',
        'GETTING_STARTED.md',
    ]
    
    all_present = True
    for file in required_files:
        path = Path(file)
        if path.exists():
            size = path.stat().st_size
            print(f"  ✓ {file:<30} ({size:>8} bytes)")
        else:
            print(f"  ✗ {file:<30} (MISSING)")
            all_present = False
    
    return all_present

def check_dependencies():
    """Check if Python dependencies are installed."""
    print_section("📦 Python Dependencies")
    
    required_packages = {
        'streamlit': '1.28.1+',
        'numpy': '1.24.3+',
        'cv2': '4.8.0+',  # opencv-python
        'pydicom': '2.4.3+',
        'matplotlib': '3.7.2+',
        'skimage': '0.21.0+',  # scikit-image
        'scipy': '1.11.1+',
        'PIL': '10.0.0+',  # pillow
    }
    
    missing = []
    
    for package, version in required_packages.items():
        try:
            mod = __import__(package)
            print(f"  ✓ {package:<20} {version:<10} (installed)")
        except ImportError:
            print(f"  ✗ {package:<20} {version:<10} (MISSING)")
            missing.append(package)
    
    if missing:
        print(f"\n⚠️  Missing packages: {', '.join(missing)}")
        print(f"\nInstall with: pip install -r requirements.txt")
        return False
    
    return True

def test_imports():
    """Test if core modules can be imported."""
    print_section("🧪 Import Tests")
    
    tests = [
        ('preprocessing', 'Preprocessing module'),
        ('model', 'Detection model'),
        ('explainability', 'Explainability engine'),
        ('utils', 'Utilities module'),
    ]
    
    all_ok = True
    
    for module_name, description in tests:
        try:
            __import__(module_name)
            print(f"  ✓ {module_name:<20} ({description})")
        except Exception as e:
            print(f"  ✗ {module_name:<20} Error: {e}")
            all_ok = False
    
    return all_ok

def print_quickstart():
    """Print quickstart instructions."""
    print_header("🚀 QUICKSTART")
    
    print("""
To run DeepLung 3D immediately:

  1. Make sure all dependencies are installed:
     
     pip install -r requirements.txt

  2. Start the Streamlit application:
     
     streamlit run app.py

  3. The app will open in your browser at:
     
     http://localhost:8501

  4. Toggle "Demo Mode" ON to use synthetic data

  5. Click "Generate New Demo Scan" to create a test CT

  6. Click "Run Analysis" to see AI in action

Done! Enjoy the demo! 🎉
""")

def print_documentation():
    """Print documentation guide."""
    print_header("📖 DOCUMENTATION GUIDE")
    
    docs = [
        ("GETTING_STARTED.md", "5-minute quick start (START HERE)"),
        ("README.md", "Complete system documentation"),
        ("CONFIG.md", "Configuration & customization guide"),
        ("EXAMPLES.md", "50+ code examples"),
        ("PROJECT_SUMMARY.md", "Project overview"),
        ("FILE_INDEX.md", "Complete file reference"),
    ]
    
    print("\nRead these in order:\n")
    for i, (file, description) in enumerate(docs, 1):
        print(f"  {i}. {file:<30} - {description}")

def print_troubleshooting():
    """Print troubleshooting tips."""
    print_header("🆘 TROUBLESHOOTING")
    
    issues = [
        ("ModuleNotFoundError", "pip install streamlit"),
        ("Port 8501 already in use", "streamlit run app.py --server.port 8502"),
        ("DICOM not found", "pip install pydicom"),
        ("OpenCV error", "pip install opencv-python"),
        ("Slow performance", "Reduce volume size in utils.py"),
    ]
    
    print("\nCommon issues and solutions:\n")
    for issue, solution in issues:
        print(f"  Problem: {issue}")
        print(f"  Solution: {solution}\n")

def print_features():
    """Print system features."""
    print_header("✨ SYSTEM FEATURES")
    
    features = [
        "✓ DICOM CT scan upload & processing",
        "✓ AI-powered 3D nodule detection",
        "✓ Multi-factor risk scoring (0-100%)",
        "✓ Explainable AI with Grad-CAM heatmaps",
        "✓ Clinical decision support",
        "✓ Emergency alert system (>85% risk)",
        "✓ Beautiful Streamlit dashboard",
        "✓ Demo mode with synthetic CT generation",
        "✓ Interactive slice viewer",
        "✓ Real-time visualization",
        "✓ Patient tracking",
        "✓ Report generation & download",
    ]
    
    for feature in features:
        print(f"  {feature}")

def main():
    """Main startup verification."""
    
    print_header("DEEPLUNG 3D - STARTUP VERIFICATION")
    
    print("\nVerifying your environment...\n")
    
    # Run checks
    files_ok = check_environment()
    deps_ok = check_dependencies()
    imports_ok = test_imports()
    
    # Print features
    print_features()
    
    # Print documentation guide
    print_documentation()
    
    # Print troubleshooting
    print_troubleshooting()
    
    # Print quickstart
    print_quickstart()
    
    # Summary
    print_header("📋 VERIFICATION SUMMARY")
    
    if files_ok and deps_ok and imports_ok:
        print("""
✅ All checks passed!

Your environment is ready. Next step:

  streamlit run app.py

Then read GETTING_STARTED.md for the first-time user guide.
""")
    else:
        print("""
⚠️ Some issues detected. Please:

1. Install missing dependencies:
   pip install -r requirements.txt

2. Verify all files are present in this directory

3. Run this script again to recheck

See troubleshooting section above for specific issues.
""")
    
    print_header("🎉 READY TO START?")
    print("""
Run this command:

  streamlit run app.py

See you in the dashboard! 🚀
""")

if __name__ == '__main__':
    main()
