"""
QUICKSTART GUIDE - DeepLung 3D
Run this to verify your setup and test the demo
"""

#!/usr/bin/env python3
import sys
import subprocess

print("=" * 70)
print("DeepLung 3D - Installation & Startup Guide")
print("=" * 70)

def check_python_version():
    """Verify Python version."""
    version = sys.version_info
    print(f"\n✓ Python version: {version.major}.{version.minor}.{version.micro}")
    
    if version.major == 3 and version.minor >= 8:
        print("✓ Python version compatible")
        return True
    else:
        print("✗ Please use Python 3.8 or higher")
        return False


def check_dependencies():
    """Check if dependencies are installed."""
    required = {
        'streamlit': '≥1.28',
        'numpy': '≥1.24',
        'opencv-python': '≥4.8',
        'pydicom': '≥2.4',
        'matplotlib': '≥3.7',
        'scipy': '≥1.11',
        'PIL': '≥10.0',
    }
    
    print("\n📦 Checking dependencies:")
    missing = []
    
    for package in required.keys():
        try:
            __import__(package if package != 'PIL' else 'PIL')
            print(f"  ✓ {package}")
        except ImportError:
            print(f"  ✗ {package} (MISSING)")
            missing.append(package)
    
    if missing:
        print(f"\n⚠️  Missing packages: {', '.join(missing)}")
        print("\nInstall with:")
        print("  pip install -r requirements.txt")
        return False
    
    return True


def test_imports():
    """Test if core modules can be imported."""
    print("\n🔧 Testing core modules:")
    
    modules = ['preprocessing', 'model', 'explainability', 'utils']
    
    for module in modules:
        try:
            __import__(module)
            print(f"  ✓ {module}.py")
        except Exception as e:
            print(f"  ✗ {module}.py - Error: {e}")
            return False
    
    return True


def start_app():
    """Start Streamlit app."""
    print("\n" + "="*70)
    print("🚀 Starting DeepLung 3D Application...")
    print("="*70)
    print("\nThe app will open at: http://localhost:8501")
    print("Press Ctrl+C to stop the server\n")
    
    try:
        subprocess.run(['streamlit', 'run', 'app.py'], check=False)
    except KeyboardInterrupt:
        print("\n\n👋 Shutting down...")
    except FileNotFoundError:
        print("✗ Streamlit not found. Install with: pip install streamlit")
        return False
    
    return True


def main():
    """Main startup sequence."""
    
    # Check Python version
    if not check_python_version():
        print("\n❌ Setup failed: Incompatible Python version")
        return
    
    # Check dependencies
    if not check_dependencies():
        print("\n❌ Setup failed: Missing dependencies")
        print("   Run: pip install -r requirements.txt")
        return
    
    # Test imports
    if not test_imports():
        print("\n❌ Setup failed: Module import error")
        return
    
    print("\n✓ All checks passed!")
    
    # Ask to start
    response = input("\n🎯 Start DeepLung 3D now? (y/n): ").lower().strip()
    
    if response in ['y', 'yes']:
        start_app()
    else:
        print("\nTo start later, run: streamlit run app.py")


if __name__ == '__main__':
    main()
