"""
CONFIGURATION & ADVANCED USAGE
================================

This file documents configuration options and advanced usage patterns
for DeepLung 3D. Use this to customize the system for your needs.
"""

# ============================================================================
# 1. DETECTION PARAMETERS
# ============================================================================

# Located in: model.py -> MockNoduleDetector class

# Adjust minimum and maximum nodule sizes (in mm)
NODULE_MIN_SIZE = 2.0    # Minimum nodule diameter to report
NODULE_MAX_SIZE = 50.0   # Maximum nodule diameter (larger = artifact?)

# Candidate detection threshold
DETECTION_THRESHOLD = 0.90  # Higher = more conservative (fewer false positives)
MAX_NODULES_PER_SCAN = 5    # Maximum nodules to report


# ============================================================================
# 2. RISK SCORING WEIGHTS
# ============================================================================

# Located in: model.py -> _compute_nodule_risk()

# Adjust how different factors contribute to risk score:
RISK_WEIGHTS = {
    'size': 0.40,           # 40% weight: nodule diameter
    'density': 0.30,        # 30% weight: tissue density
    'irregularity': 0.20,   # 20% weight: shape irregularity
    'confidence': 0.10,     # 10% weight: detection confidence
}

# Size risk thresholds
SIZE_THRESHOLDS = {
    'low': 5,       # mm - below this is generally benign
    'medium': 10,   # mm
    'high': 20,     # mm - above this is concerning
}

# Density interpretation
DENSITY_THRESHOLDS = {
    'benign': 0.5,          # Below 50% = likely benign
    'indeterminate': 0.7,   # 50-70% = needs follow-up
    'suspicious': 0.8,      # Above 70% = concerning
}


# ============================================================================
# 3. CLINICAL DECISION THRESHOLDS
# ============================================================================

# Located in: model.py and utils.py

RISK_LEVELS = {
    'LOW': (0, 30),         # Annual screening
    'MEDIUM': (30, 70),     # Follow-up CT in 3-6 months
    'HIGH': (70, 100),      # Immediate biopsy recommended
}

# Critical case threshold for emergency alert
CRITICAL_RISK_THRESHOLD = 85  # Show red alert if > 85%


# ============================================================================
# 4. PREPROCESSING PARAMETERS
# ============================================================================

# Located in: preprocessing.py

# Hounsfield Unit normalization range
HU_MIN = -1000    # Lung air
HU_MAX = 400      # Soft tissue/bone

# Resampling target (isotropic voxel size in mm)
TARGET_VOXEL_SPACING = (1.0, 1.0, 1.0)

# Lung segmentation parameters
LUNG_THRESHOLD = 0.3        # Intensity threshold for lung tissue
LUNG_MIN_SIZE = 100         # Minimum connected component size (voxels)


# ============================================================================
# 5. EXPLAINABILITY PARAMETERS
# ============================================================================

# Located in: explainability.py

# Heatmap generation
HEATMAP_METHOD = 'gaussian'  # Options: 'gaussian', 'gradcam'
HEATMAP_SIGMA = 5            # Gaussian blur standard deviation
ATTENTION_THRESHOLD = 0.3    # Threshold for attention region extraction

# Colormap for heatmap visualization
HEATMAP_COLORMAP = 'hot'     # Options: 'jet', 'hot', 'viridis', 'plasma'


# ============================================================================
# 6. VISUALIZATION PARAMETERS
# ============================================================================

# Located in: utils.py and app.py

# Default overlay settings
DEFAULT_HEATMAP_ALPHA = 0.6  # 0-1, transparency of heatmap overlay
DEFAULT_BBOX_COLOR = (0, 255, 0)  # Green (BGR)
DEFAULT_BBOX_THICKNESS = 3

# Image display size
SLICE_DISPLAY_WIDTH = 512
SLICE_DISPLAY_HEIGHT = 512


# ============================================================================
# 7. SYNTHETIC DATA GENERATION
# ============================================================================

# Located in: utils.py -> simulate_3d_ctscan()

# Synthetic scan parameters
SYNTHETIC_VOLUME_SHAPE = (256, 256, 64)  # (height, width, depth)
SYNTHETIC_LUNG_CENTER = (128, 128)       # (y, x) position
SYNTHETIC_LUNG_RADIUS = 90                # Approximate lung boundary
NUM_SYNTHETIC_NODULES = 1                 # Number to simulate
SYNTHETIC_NODULE_RADIUS = 8               # Approximate size

# Noise parameters for realistic appearance
BACKGROUND_NOISE_MEAN = -400     # Air
BACKGROUND_NOISE_STD = 50
LUNG_TISSUE_MEAN = -300
LUNG_TISSUE_STD = 60
NODULE_DENSITY_MEAN = 20         # Solid tissue
NODULE_DENSITY_STD = 30


# ============================================================================
# 8. STREAMLIT APP CONFIGURATION
# ============================================================================

# Located in: app.py

# Default demo mode setting
DEFAULT_DEMO_MODE = True

# Cache settings
CACHE_TTL_SECONDS = 3600     # Cache synthetic scans for 1 hour

# Update intervals
CHART_UPDATE_INTERVAL = 100   # Update charts every N ms
SLICE_UPDATE_INTERVAL = 50    # Update slice display every N ms


# ============================================================================
# 9. EXAMPLE: CUSTOMIZING RISK CALCULATION
# ============================================================================

"""
To create a custom risk scoring algorithm:

1. Edit model.py -> MockNoduleDetector._compute_nodule_risk()

BEFORE:
    size_risk = min(40, (nodule.size / 50) * 40)
    density_risk = (nodule.density ** 2) * 30
    irregularity_risk = (nodule.irregularity ** 1.5) * 20
    confidence_risk = (nodule.confidence ** 2) * 10
    total_risk = size_risk + density_risk + irregularity_risk + confidence_risk

AFTER (Example: More aggressive scoring):
    size_risk = min(50, (nodule.size / 30) * 50)  # Lower threshold = higher risk
    density_risk = (nodule.density ** 1.8) * 30   # More sensitive to density
    irregularity_risk = (nodule.irregularity ** 1.3) * 20
    confidence_risk = (nodule.confidence ** 1.5) * 10
    total_risk = size_risk + density_risk + irregularity_risk + confidence_risk

2. Test with demo data to verify behavior
3. Validate against known cases
"""


# ============================================================================
# 10. EXAMPLE: ADJUSTING HEATMAP SENSITIVITY
# ============================================================================

"""
To change how strong the heatmap signal is:

Located in: explainability.py -> ExplainabilityEngine._create_nodule_heatmap()

INCREASE sensitivity (more spread):
    For parameter 'sigma', use larger values (e.g., 8-10 instead of 5)
    
DECREASE sensitivity (more compact):
    For parameter 'sigma', use smaller values (e.g., 2-3 instead of 5)

CHANGE intensity:
    The 'intensity' parameter controls peak brightness (0-1)
    Higher = more attention drawn to this region
"""


# ============================================================================
# 11. EXAMPLE: CUSTOM PREPROCESSING
# ============================================================================

"""
To add custom preprocessing steps:

1. Edit preprocessing.py -> preprocess_ct_scan()

Add before lung segmentation:
    # Custom: Equalize histogram for better contrast
    from scipy.ndimage import equalize_hist
    normalized = equalize_hist(normalized)

Add before returning:
    # Custom: Apply bilateral filter for edge preservation
    from scipy.ndimage import bilateral_filter
    masked_volume = bilateral_filter(masked_volume, sigma_spatial=1.5, sigma_range=0.1)
"""


# ============================================================================
# 12. DICOM METADATA TO EXTRACT
# ============================================================================

"""
When loading real DICOM files, useful metadata:

# Patient information
- Patient Name: dicom_data.PatientName
- Patient ID: dicom_data.PatientID
- Patient Age: dicom_data.PatientAge
- Patient Sex: dicom_data.PatientSex

# Study information
- Study Date: dicom_data.StudyDate
- Study Time: dicom_data.StudyTime
- Modality: dicom_data.Modality (should be 'CT')

# Image information
- Rows: dicom_data.Rows (height)
- Columns: dicom_data.Columns (width)
- Slice Location: dicom_data.SliceLocation
- Slice Thickness: dicom_data.SliceThickness

# Calibration
- Rescale Slope: dicom_data.RescaleSlope
- Rescale Intercept: dicom_data.RescaleIntercept
- (These convert pixel values to Hounsfield Units)
"""


# ============================================================================
# 13. PERFORMANCE OPTIMIZATION TIPS
# ============================================================================

"""
If the app is running slow:

1. REDUCE volume size:
   - Edit utils.py -> simulate_3d_ctscan()
   - Change from (256, 256, 64) to (128, 128, 32)
   - Trade-off: Lower resolution but faster processing

2. REDUCE preprocessing iterations:
   - Edit preprocessing.py -> lung_segmentation()
   - Change iterations from 2 to 1
   - Trade-off: Faster but less clean segmentation

3. LIMIT nodule detection:
   - Edit model.py -> _filter_candidates()
   - Return fewer nodules (e.g., 3 instead of 5)
   - Trade-off: Faster but may miss real nodules

4. DISABLE heatmap generation:
   - Edit app.py -> process_scan()
   - Comment out heatmap generation line
   - Trade-off: Better performance but lose explainability

5. USE GPU:
   - For production, install CuPy for GPU acceleration
   - Replace NumPy operations with GPU-accelerated versions
"""


# ============================================================================
# 14. TESTING CHECKLIST
# ============================================================================

"""
Before deploying, verify:

□ App starts without errors: streamlit run app.py
□ Demo mode generates synthetic scan
□ Nodules are detected and displayed
□ Heatmap overlay works correctly
□ Risk score is in 0-100 range
□ Clinical recommendations appear
□ Risk alerts show when needed (>85%)
□ All visualization modes work
□ Patient info fields save correctly
□ Report download functions
□ UI is responsive and fast
□ No crashes with edge cases (empty scan, etc.)
"""


# ============================================================================
# 15. PRODUCTION DEPLOYMENT NOTES
# ============================================================================

"""
For real clinical deployment:

SAFETY:
1. Use real trained 3D CNN model (not mock)
2. Obtain FDA/CE regulatory approval
3. Validate on large clinical dataset
4. Implement audit logging
5. Add role-based access control (RBAC)
6. Encrypt patient data at rest and in transit

INTEGRATION:
1. Connect to PACS system for DICOM pull
2. Integrate with EHR for patient data
3. Add HL7/FHIR messaging support
4. Implement study tracking workflow

QUALITY:
1. Monitor model performance continuously
2. Implement quality assurance checks
3. Add confidence intervals to predictions
4. Version control model updates
5. Document all changes

COMPLIANCE:
1. HIPAA compliance for patient data
2. GDPR compliance for EU patients
3. Data retention policies
4. Audit trail logging
5. Incident response procedures
"""


if __name__ == '__main__':
    print("This is a configuration reference file.")
    print("Edit values in this file to customize DeepLung 3D behavior.")
    print("See comments above for guidance on each parameter.")
