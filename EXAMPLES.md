# DeepLung 3D - Code Examples & Usage Patterns

This document provides practical examples for using and extending DeepLung 3D.

---

## 1. Running the Application

### Basic Startup
```bash
# Simple startup
streamlit run app.py

# Custom port
streamlit run app.py --server.port 8502

# Run in headless mode (for servers)
streamlit run app.py --logger.level=info --client.showErrorDetails=false
```

### From Python Script
```python
import subprocess
import time

# Start Streamlit in background
process = subprocess.Popen(['streamlit', 'run', 'app.py'])

# Wait for startup
time.sleep(5)

# Open browser
import webbrowser
webbrowser.open('http://localhost:8501')

# Process runs until terminated
process.wait()
```

---

## 2. Processing CT Scans

### Load and Process DICOM

```python
from preprocessing import (
    load_dicom_file, 
    dicom_to_volume,
    preprocess_ct_scan
)
import numpy as np

# Load single DICOM file
dicom_path = "path/to/scan.dcm"
dicom_data = load_dicom_file(dicom_path)

# Convert to pixel array
pixel_array = dicom_to_volume(dicom_data)

# Full preprocessing pipeline
preprocessed_volume, lung_mask = preprocess_ct_scan(pixel_array)

print(f"Volume shape: {preprocessed_volume.shape}")
print(f"Value range: [{preprocessed_volume.min():.2f}, {preprocessed_volume.max():.2f}]")
```

### Process Multiple Series

```python
from preprocessing import load_dicom_series
import glob

# Find all DICOM files in directory
dicom_files = glob.glob("path/to/dicoms/*.dcm")
dicom_files = sorted(dicom_files)

# Load as 3D volume
volume = load_dicom_series(dicom_files)
print(f"3D volume shape: {volume.shape}")
```

---

## 3. Nodule Detection

### Basic Detection

```python
from model import MockNoduleDetector
from preprocessing import preprocess_ct_scan
import numpy as np

# Create synthetic volume or load real data
volume = np.random.randn(256, 256, 64)  # Replace with real data

# Preprocess
preprocessed_volume, lung_mask = preprocess_ct_scan(volume)

# Detect nodules
detector = MockNoduleDetector()
nodules = detector.detect(preprocessed_volume, lung_mask)

# Compute risk scores
nodules = detector.compute_risk_scores(nodules)

# Print results
for i, nodule in enumerate(nodules, 1):
    print(f"Nodule {i}:")
    print(f"  Location: {nodule.center}")
    print(f"  Size: {nodule.size:.1f} mm")
    print(f"  Risk Score: {nodule.risk_score:.1f}%")
    print(f"  Density: {nodule.density:.2f}")
    print(f"  Irregularity: {nodule.irregularity:.2f}")
```

### Get Overall Risk

```python
from model import compute_overall_risk

# After detecting nodules...
overall_risk = compute_overall_risk(nodules)

print(f"Overall risk: {overall_risk:.1f}%")

# Determine clinical action
if overall_risk < 30:
    action = "Annual screening"
elif overall_risk < 70:
    action = "Follow-up CT in 3-6 months"
else:
    action = "Immediate biopsy recommended"

print(f"Recommendation: {action}")
```

---

## 4. Explainability & Heatmaps

### Generate Heatmaps

```python
from explainability import get_explainability_engine
from utils import get_slice, overlay_heatmap_on_slice
import matplotlib.pyplot as plt

# Get explainability engine
engine = get_explainability_engine()

# Generate 3D heatmap from nodules
heatmap_3d = engine.generate_heatmap_3d(preprocessed_volume, nodules)

# Extract slice at index 32
ct_slice = get_slice(preprocessed_volume, 32, axis=2)
hm_slice = get_slice(heatmap_3d, 32, axis=2)

# Overlay heatmap on CT slice
visualization = overlay_heatmap_on_slice(ct_slice, hm_slice, alpha=0.6)

# Display
plt.figure(figsize=(8, 8))
plt.imshow(visualization)
plt.title("CT with Attention Heatmap")
plt.axis('off')
plt.show()
```

### Get Feature Importance

```python
# Get human-readable explanations
explanations = engine.generate_feature_importance(preprocessed_volume, nodules)

for exp in explanations:
    print(f"\nNodule Analysis:")
    print(f"  Location: {exp['location']}")
    print(f"  Size: {exp['size_mm']}")
    print(f"  Density: {exp['density']}")
    print(f"  Risk Factors:")
    for factor in exp['factors']:
        print(f"    - {factor}")
```

### Get Clinical Recommendation

```python
level, findings, urgency = engine.get_recommendation_explanation(overall_risk)

print(f"Risk Level: {level}")
print(f"Urgency: {urgency}")
print(f"Clinical Findings:")
for finding in findings:
    print(f"  • {finding}")
```

---

## 5. Visualization & Display

### Interactive Slice Viewer

```python
from utils import get_slice, normalize_volume, draw_bounding_boxes
import matplotlib.pyplot as plt

# Get slice
volume_normalized = normalize_volume(preprocessed_volume)
ct_slice = get_slice(volume_normalized, 32, axis=2)

# Get bounding boxes for nodules
bboxes = []
for nodule in nodules:
    bbox = {
        'center': nodule.center,
        'radius': nodule.radius
    }
    # Convert to 2D coordinates
    bbox_2d = (
        int(nodule.center[1] - nodule.radius),
        int(nodule.center[0] - nodule.radius),
        int(nodule.center[1] + nodule.radius),
        int(nodule.center[0] + nodule.radius)
    )
    bboxes.append(bbox_2d)

# Draw and display
visualization = draw_bounding_boxes(ct_slice, bboxes)

plt.figure(figsize=(8, 8))
plt.imshow(visualization, cmap='gray')
plt.title(f"Slice {32} with Detected Nodules")
plt.axis('off')
plt.show()
```

### Create Multi-Panel Figure

```python
import matplotlib.pyplot as plt
from utils import get_slice, normalize_volume, overlay_heatmap_on_slice

fig, axes = plt.subplots(1, 3, figsize=(15, 5))

for idx, axis_num in enumerate([0, 1, 2]):
    # Get slice at middle position
    middle = preprocessed_volume.shape[axis_num] // 2
    ct_slice = get_slice(normalize_volume(preprocessed_volume), middle, axis=axis_num)
    hm_slice = get_slice(heatmap_3d, middle, axis=axis_num)
    
    # Overlay
    viz = overlay_heatmap_on_slice(ct_slice, hm_slice)
    
    # Display
    axes[idx].imshow(viz)
    axes[idx].set_title(f"{'XY' if axis_num==2 else 'XZ' if axis_num==1 else 'YZ'} View")
    axes[idx].axis('off')

plt.tight_layout()
plt.show()
```

---

## 6. Synthetic Data Generation

### Generate Demo Scan

```python
from utils import simulate_3d_ctscan

# Generate synthetic CT scan
volume = simulate_3d_ctscan(
    height=256,
    width=256,
    depth=64
)

print(f"Generated volume shape: {volume.shape}")
print(f"Value range: [{volume.min():.0f}, {volume.max():.0f}] HU")

# Process as normal
preprocessed, mask = preprocess_ct_scan(volume)
nodules = detector.detect(preprocessed, mask)
```

### Create Custom Synthetic Volumes

```python
import numpy as np
from scipy import ndimage

def create_custom_synthetic_volume(shape=(256, 256, 64), 
                                   num_nodules=2,
                                   nodule_size_range=(5, 15)):
    """Create customized synthetic CT volume."""
    
    volume = np.zeros(shape)
    
    # Add lung tissue
    h, w, d = shape
    center_h, center_w = h // 2, w // 2
    
    y, x, z = np.ogrid[:h, :w, :d]
    
    # Left lung
    left_lung = ((x - center_w + 80)**2 + (y - center_h)**2) < 8000
    volume[left_lung] = np.random.normal(-300, 60, np.sum(left_lung))
    
    # Right lung  
    right_lung = ((x - center_w - 80)**2 + (y - center_h)**2) < 8000
    volume[right_lung] = np.random.normal(-300, 60, np.sum(right_lung))
    
    # Add nodules
    for _ in range(num_nodules):
        # Random position
        nodule_x = np.random.randint(center_w - 60, center_w + 60)
        nodule_y = np.random.randint(center_h - 60, center_h + 60)
        nodule_z = np.random.randint(d // 4, 3 * d // 4)
        
        # Random size
        radius = np.random.uniform(*nodule_size_range)
        
        # Create nodule
        nodule_mask = ((x - nodule_x)**2 + (y - nodule_y)**2 + 
                       (z - nodule_z)**2) < radius**2
        volume[nodule_mask] = np.random.normal(40, 25, np.sum(nodule_mask))
    
    # Clip to realistic HU range
    volume = np.clip(volume, -1000, 400)
    
    return volume

# Use it
custom_volume = create_custom_synthetic_volume(
    shape=(256, 256, 64),
    num_nodules=3,
    nodule_size_range=(5, 20)
)
```

---

## 7. Batch Processing

### Process Multiple Scans

```python
import glob
import json
from preprocessing import preprocess_ct_scan
from model import MockNoduleDetector

# Find all scan directories
scan_dirs = glob.glob("data/scans/*")

results = []

for scan_dir in scan_dirs:
    print(f"Processing {scan_dir}...")
    
    # Load scan (assuming it's stored as NPY)
    volume = np.load(f"{scan_dir}/volume.npy")
    
    try:
        # Process
        preprocessed, mask = preprocess_ct_scan(volume)
        detector = MockNoduleDetector()
        nodules = detector.detect(preprocessed, mask)
        nodules = detector.compute_risk_scores(nodules)
        
        # Compute stats
        from model import compute_overall_risk
        overall_risk = compute_overall_risk(nodules)
        
        # Store result
        result = {
            'scan': scan_dir,
            'num_nodules': len(nodules),
            'overall_risk': overall_risk,
            'nodules': [
                {
                    'center': nodule.center,
                    'size': nodule.size,
                    'risk_score': nodule.risk_score
                }
                for nodule in nodules
            ]
        }
        
        results.append(result)
        print(f"  ✓ Found {len(nodules)} nodules, Risk: {overall_risk:.1f}%")
        
    except Exception as e:
        print(f"  ✗ Error: {e}")

# Save results
with open("results.json", "w") as f:
    json.dump(results, f, indent=2)

print(f"\nProcessed {len(results)} scans")
```

---

## 8. Custom Risk Scoring

### Implement Custom Scoring

```python
from model import Nodule

def custom_risk_score(nodule: Nodule) -> float:
    """
    Custom risk scoring function.
    Replace default with your own logic.
    """
    
    # Option 1: Size only
    if nodule.size > 20:
        return 85.0
    elif nodule.size > 10:
        return 50.0
    else:
        return 15.0

# Use in detection
detector = MockNoduleDetector()
nodules = detector.detect(preprocessed_volume, lung_mask)

# Apply custom scoring
for nodule in nodules:
    nodule.risk_score = custom_risk_score(nodule)

# Verify
for nodule in nodules:
    print(f"Custom risk: {nodule.risk_score:.1f}%")
```

### Parameter Sensitivity Analysis

```python
import numpy as np

# Test different risk parameters
size_weights = [0.3, 0.4, 0.5]
density_weights = [0.2, 0.3, 0.4]

results_matrix = []

for size_w in size_weights:
    row = []
    for density_w in density_weights:
        # Compute risk with these weights
        risk = (nodule.size / 50 * 100 * size_w + 
                nodule.density * 100 * density_w)
        row.append(risk)
    results_matrix.append(row)

# Visualize
import matplotlib.pyplot as plt
plt.imshow(results_matrix, cmap='RdYlGn_r')
plt.colorbar(label='Risk Score')
plt.xlabel('Density Weight')
plt.ylabel('Size Weight')
plt.title('Risk Score Sensitivity Analysis')
plt.show()
```

---

## 9. Integration Examples

### With Jupyter Notebook

```python
# In Jupyter cell
import sys
sys.path.insert(0, 'path/to/deeplung3d')

from preprocessing import preprocess_ct_scan
from model import MockNoduleDetector
from utils import simulate_3d_ctscan
import matplotlib.pyplot as plt

# Generate demo
volume = simulate_3d_ctscan()

# Process
preprocessed, mask = preprocess_ct_scan(volume)
detector = MockNoduleDetector()
nodules = detector.detect(preprocessed, mask)

# Display
for nodule in nodules:
    print(f"Nodule at {nodule.center}: Risk {nodule.risk_score:.1f}%")
```

### Export Results to CSV

```python
import pandas as pd

# Collect nodule data
data = []
for i, scan_path in enumerate(scan_paths):
    volume = np.load(scan_path)
    preprocessed, mask = preprocess_ct_scan(volume)
    nodules = detector.detect(preprocessed, mask)
    
    for j, nodule in enumerate(nodules):
        data.append({
            'scan_id': i,
            'nodule_id': j,
            'center_x': nodule.center[0],
            'center_y': nodule.center[1],
            'center_z': nodule.center[2],
            'size_mm': nodule.size,
            'density': nodule.density,
            'irregularity': nodule.irregularity,
            'risk_score': nodule.risk_score
        })

# Save to CSV
df = pd.DataFrame(data)
df.to_csv('nodule_results.csv', index=False)
print(f"Saved {len(df)} nodule detections to CSV")
```

### REST API Integration (Flask)

```python
from flask import Flask, request, jsonify
import numpy as np
from preprocessing import preprocess_ct_scan
from model import MockNoduleDetector

app = Flask(__name__)
detector = MockNoduleDetector()

@app.route('/analyze', methods=['POST'])
def analyze_scan():
    """Analyze uploaded scan and return results."""
    
    try:
        # Get uploaded volume (as NPY)
        file = request.files['scan']
        volume = np.load(file)
        
        # Process
        preprocessed, mask = preprocess_ct_scan(volume)
        nodules = detector.detect(preprocessed, mask)
        nodules = detector.compute_risk_scores(nodules)
        
        # Format response
        results = {
            'num_nodules': len(nodules),
            'nodules': [
                {
                    'center': list(n.center),
                    'size': float(n.size),
                    'risk_score': float(n.risk_score)
                }
                for n in nodules
            ]
        }
        
        return jsonify(results)
    
    except Exception as e:
        return jsonify({'error': str(e)}), 400

if __name__ == '__main__':
    app.run(debug=True)
```

---

## 10. Performance Optimization

### Profile Code Execution

```python
import cProfile
import pstats
from io import StringIO

def run_analysis():
    volume = simulate_3d_ctscan()
    preprocessed, mask = preprocess_ct_scan(volume)
    nodules = detector.detect(preprocessed, mask)
    nodules = detector.compute_risk_scores(nodules)

# Profile
profiler = cProfile.Profile()
profiler.enable()

run_analysis()

profiler.disable()
stats = pstats.Stats(profiler)
stats.sort_stats('cumulative')
stats.print_stats(10)  # Top 10 functions
```

### Time Different Stages

```python
import time

volume = simulate_3d_ctscan()

# Preprocessing time
t0 = time.time()
preprocessed, mask = preprocess_ct_scan(volume)
preprocess_time = time.time() - t0

# Detection time
t0 = time.time()
nodules = detector.detect(preprocessed, mask)
detect_time = time.time() - t0

# Risk scoring time
t0 = time.time()
nodules = detector.compute_risk_scores(nodules)
score_time = time.time() - t0

print(f"Preprocessing: {preprocess_time:.2f}s")
print(f"Detection: {detect_time:.2f}s")
print(f"Scoring: {score_time:.2f}s")
print(f"Total: {preprocess_time + detect_time + score_time:.2f}s")
```

---

## 11. Validation & Testing

### Unit Tests

```python
import unittest
from preprocessing import normalize_hounsfield_units, generate_lung_mask
from model import compute_overall_risk, Nodule

class TestDeepLung(unittest.TestCase):
    
    def setUp(self):
        """Create test data."""
        self.volume = np.random.rand(128, 128, 32)
    
    def test_normalize_hu(self):
        """Test HU normalization."""
        normalized = normalize_hounsfield_units(self.volume)
        self.assertTrue(0 <= normalized.min() <= normalized.max() <= 1)
    
    def test_lung_segmentation(self):
        """Test lung segmentation."""
        mask = generate_lung_mask(self.volume)
        self.assertEqual(mask.shape, self.volume.shape)
        self.assertTrue(np.all((mask == 0) | (mask == 1)))
    
    def test_risk_computation(self):
        """Test risk score computation."""
        nodules = [
            Nodule(
                center=(64, 64, 16),
                radius=5,
                confidence=0.8,
                size=10,
                density=0.6,
                irregularity=0.4,
                risk_score=0
            )
        ]
        
        overall_risk = compute_overall_risk(nodules)
        self.assertTrue(0 <= overall_risk <= 100)

if __name__ == '__main__':
    unittest.main()
```

---

## More Examples

See [README.md](README.md) and [CONFIG.md](CONFIG.md) for additional documentation and configuration examples.

Good luck! 🎓
