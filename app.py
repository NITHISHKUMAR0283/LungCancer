"""
DeepLung 3D: AI-Powered Lung Nodule Detection & Risk Analysis System
Main Streamlit Application Dashboard

This is a hackathon-ready system for detecting and analyzing lung nodules in CT scans.
Features include explainable AI, clinical decision support, and emergency alerts.
"""

import streamlit as st
import numpy as np
import matplotlib.pyplot as plt
from io import BytesIO
import os
from datetime import datetime
import json
import logging
from pathlib import Path
import cv2
import pydicom
from tempfile import NamedTemporaryFile

logger = logging.getLogger(__name__)

# Import core modules
from preprocessing import preprocess_ct_scan
from model import MockNoduleDetector, compute_overall_risk, get_nodule_bounding_boxes
from explainability import get_explainability_engine
from utils import (
    normalize_volume, get_slice, overlay_heatmap_on_slice, 
    draw_bounding_boxes, get_risk_color, get_risk_level_text,
    get_clinical_recommendation, get_cached_sample_scan,
    simulate_3d_ctscan
)

# Import LIDC utilities (for real data support)
try:
    from lidc_utils import get_lidc_dataset
    LIDC_AVAILABLE = True
except ImportError:
    LIDC_AVAILABLE = False

# Import reconstruction module (for proper DICOM windowing)
try:
    from reconstruction import reconstruct_3d_volume, find_dicom_series, LUNG_WINDOW
    RECONSTRUCTION_AVAILABLE = True
except ImportError:
    RECONSTRUCTION_AVAILABLE = False

# ============================================================================
# PAGE CONFIG
# ============================================================================

st.set_page_config(
    page_title="DeepLung 3D - Lung Nodule Detection",
    page_icon="🫁",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
    <style>
    .metric-card {
        background-color: #f0f2f6;
        padding: 20px;
        border-radius: 10px;
        text-align: center;
    }
    .risk-high {
        background-color: #ffe6e6;
        border-left: 5px solid #e74c3c;
        padding: 15px;
        border-radius: 5px;
        margin: 10px 0;
    }
    .risk-medium {
        background-color: #fff8e6;
        border-left: 5px solid #f39c12;
        padding: 15px;
        border-radius: 5px;
        margin: 10px 0;
    }
    .risk-low {
        background-color: #e6f7e6;
        border-left: 5px solid #2ecc71;
        padding: 15px;
        border-radius: 5px;
        margin: 10px 0;
    }
    .alert-urgent {
        background-color: #ff4444;
        color: white;
        padding: 20px;
        border-radius: 5px;
        font-weight: bold;
        text-align: center;
        font-size: 18px;
        margin: 20px 0;
        animation: blink 1s infinite;
    }
    @keyframes blink {
        0%, 50% { opacity: 1; }
        51%, 100% { opacity: 0.7; }
    }
    </style>
""", unsafe_allow_html=True)


# ============================================================================
# SESSION STATE INITIALIZATION
# ============================================================================

if 'volume' not in st.session_state:
    st.session_state.volume = None
if 'nodules' not in st.session_state:
    st.session_state.nodules = []
if 'risk_score' not in st.session_state:
    st.session_state.risk_score = 0.0
if 'heatmap_3d' not in st.session_state:
    st.session_state.heatmap_3d = None
if 'slice_index' not in st.session_state:
    st.session_state.slice_index = 0
if 'patient_id' not in st.session_state:
    st.session_state.patient_id = ""
if 'scan_timestamp' not in st.session_state:
    st.session_state.scan_timestamp = None
if 'lidc_metadata' not in st.session_state:
    st.session_state.lidc_metadata = {}
if 'video_data' not in st.session_state:
    st.session_state.video_data = None
if 'video_metadata' not in st.session_state:
    st.session_state.video_metadata = {}


# ============================================================================
# VIDEO HELPER FUNCTIONS (from dicom_video_player.py)
# ============================================================================

def find_all_dicom_series():
    """Find all DICOM series in sample_data"""
    series_list = []
    
    for item in Path("./sample_data").rglob("*.dcm"):
        series_dir = item.parent
        dcm_files = list(series_dir.glob("*.dcm"))
        if dcm_files and series_dir not in [s[1] for s in series_list]:
            series_list.append((str(series_dir), series_dir, len(dcm_files)))
    
    return sorted(series_list, key=lambda x: x[2], reverse=True)


def load_dicom_series(series_path):
    """Load all DICOM files from directory and convert to HU"""
    series_path = Path(series_path)
    dicom_files = sorted(series_path.glob("*.dcm"))
    
    if not dicom_files:
        return None, None
    
    slices = []
    for dcm_file in dicom_files:
        try:
            dcm = pydicom.dcmread(str(dcm_file))
            slices.append(dcm)
        except Exception as e:
            logger.warning(f"Failed to read {dcm_file.name}: {e}")
    
    if not slices:
        return None, None
    
    # Sort by position
    try:
        slices = sorted(slices, key=lambda s: float(s.ImagePositionPatient[2]) if hasattr(s, 'ImagePositionPatient') else 0)
    except:
        pass
    
    # Convert to HU
    volume = np.stack([s.pixel_array for s in slices]).astype(np.float32)
    
    for i, s in enumerate(slices):
        try:
            slope = float(s.RescaleSlope) if hasattr(s, 'RescaleSlope') else 1.0
            intercept = float(s.RescaleIntercept) if hasattr(s, 'RescaleIntercept') else 0.0
            volume[i] = slope * volume[i] + intercept
        except:
            pass
    
    # Clip to HU range
    volume = np.clip(volume, -1000, 400)
    
    return volume, slices


def apply_window_level(volume, window, level):
    """Apply window/level to volume"""
    lower = level - window / 2.0
    upper = level + window / 2.0
    windowed = np.clip((volume - lower) / (upper - lower), 0, 1)
    return windowed


def create_video_from_slices(slices, output_path, fps=15, window=1600, level=-600, brightness=0, contrast=1.0):
    """Create MP4 video from DICOM slices using h264 codec"""
    
    # Apply window/level
    windowed = apply_window_level(slices, window, level)
    
    # Apply brightness and contrast
    display = np.clip(windowed * contrast + brightness, 0, 1)
    
    # Convert to 8-bit
    display_8bit = (display * 255).astype(np.uint8)
    
    # Get dimensions
    height, width = display_8bit[0].shape
    
    # Ensure dimensions are even (required for video encoding)
    width = (width // 2) * 2
    height = (height // 2) * 2
    
    logger.info(f"Creating video: {width}x{height} @ {fps} fps, {len(display_8bit)} frames")
    
    # Use H.264 codec which all browsers support
    fourcc = cv2.VideoWriter_fourcc(*'H264')
    out = cv2.VideoWriter(output_path, fourcc, float(fps), (width, height), isColor=True)
    
    if not out.isOpened():
        # Fallback to MJPEG
        logger.warning("H264 not available, trying MJPEG...")
        fourcc = cv2.VideoWriter_fourcc(*'MJPG')
        out = cv2.VideoWriter(output_path, fourcc, float(fps), (width, height), isColor=True)
    
    if not out.isOpened():
        raise RuntimeError(f"Failed to open VideoWriter for {output_path}")
    
    logger.info(f"VideoWriter opened successfully")
    
    # Write frames
    frames_written = 0
    for i, frame in enumerate(display_8bit):
        try:
            # Resize if needed
            if frame.shape[0] != height or frame.shape[1] != width:
                frame = cv2.resize(frame, (width, height), interpolation=cv2.INTER_LINEAR)
            
            # Convert grayscale to BGR
            frame_bgr = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)
            
            # Add slice text (green color)
            text = f'Slice {i+1}/{len(display_8bit)}'
            cv2.putText(frame_bgr, text, (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 255, 0), 2)
            
            # Write frame
            success = out.write(frame_bgr)
            if success:
                frames_written += 1
            else:
                logger.warning(f"Failed to write frame {i}")
        except Exception as e:
            logger.warning(f"Error writing frame {i}: {e}")
    
    out.release()
    
    logger.info(f"Video created: {output_path}, {frames_written} frames written")
    
    # Verify file was created
    if not os.path.exists(output_path):
        raise RuntimeError(f"Video file was not created: {output_path}")
    
    file_size = os.path.getsize(output_path)
    logger.info(f"Video file size: {file_size} bytes")
    
    if file_size < 1000:
        raise RuntimeError(f"Video file too small ({file_size} bytes), encoding may have failed")
    
    return output_path


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def process_scan(volume):
    """Run complete analysis pipeline on CT scan."""
    with st.spinner("🔄 Preprocessing scan..."):
        # Preprocess
        preprocessed_volume, lung_mask = preprocess_ct_scan(volume)
        
        with st.spinner("🔍 Detecting nodules..."):
            # Run detection
            detector = MockNoduleDetector()
            nodules = detector.detect(preprocessed_volume, lung_mask)
            nodules = detector.compute_risk_scores(nodules)
        
        with st.spinner("📊 Computing explainability heatmaps..."):
            # Generate heatmaps
            engine = get_explainability_engine()
            heatmap_3d = engine.generate_heatmap_3d(preprocessed_volume, nodules)
        
        # Overall risk
        overall_risk = compute_overall_risk(nodules)
        
        # Store in session
        st.session_state.volume = preprocessed_volume
        st.session_state.nodules = nodules
        st.session_state.risk_score = overall_risk
        st.session_state.heatmap_3d = heatmap_3d
        st.session_state.slice_index = preprocessed_volume.shape[2] // 2
        st.session_state.scan_timestamp = datetime.now()
        
        return True


def display_emergency_alert(risk_score):
    """Display emergency alert if risk is very high."""
    if risk_score > 85:
        st.markdown(
            '<div class="alert-urgent">⚠️ URGENT CASE – PRIORITY REVIEW REQUIRED ⚠️</div>',
            unsafe_allow_html=True
        )
        st.error(f"🚨 **CRITICAL RISK SCORE: {risk_score:.1f}%**")
        st.error("Immediate clinical intervention recommended. Escalate to senior radiologist.")


def display_risk_card(risk_score):
    """Display risk score with color coding."""
    risk_level = get_risk_level_text(risk_score)
    color = get_risk_color(risk_score)
    
    if risk_level == "HIGH":
        html_class = "risk-high"
    elif risk_level == "MEDIUM":
        html_class = "risk-medium"
    else:
        html_class = "risk-low"
    
    st.markdown(f"""
        <div class="{html_class}">
            <h3>Risk Assessment: {risk_level}</h3>
            <h2 style="margin: 10px 0;">{risk_score:.1f}%</h2>
            <p>Clinical Recommendation: <b>{get_clinical_recommendation(risk_score)}</b></p>
        </div>
    """, unsafe_allow_html=True)


def create_figure_bytes(img_array, title="", cmap='gray'):
    """Create matplotlib figure and return as bytes."""
    fig, ax = plt.subplots(figsize=(8, 8))
    
    if len(img_array.shape) == 3 and img_array.shape[2] == 3:
        # RGB image
        ax.imshow(np.clip(img_array, 0, 1))
    else:
        # Grayscale
        ax.imshow(img_array, cmap=cmap)
    
    ax.set_title(title, fontsize=14, fontweight='bold')
    ax.axis('off')
    
    buf = BytesIO()
    fig.savefig(buf, format='png', bbox_inches='tight', dpi=100)
    buf.seek(0)
    plt.close(fig)
    
    return buf


# ============================================================================
# MAIN APP
# ============================================================================

# HEADER
st.markdown("---")
col1, col2, col3 = st.columns([1, 2, 1])

with col2:
    st.markdown("""
        <h1 style='text-align: center; color: #2c3e50;'>🫁 DeepLung 3D</h1>
        <h3 style='text-align: center; color: #34495e;'>AI-Powered Lung Nodule Detection & Risk Analysis</h3>
    """, unsafe_allow_html=True)

st.markdown("---")

# ============================================================================
# SIDEBAR - CONTROLS
# ============================================================================

with st.sidebar:
    st.header("⚙️ Controls")
    
    # Data source selection
    data_source = st.radio(
        "📊 **Select Data Source**",
        options=["🎮 Demo Mode", "🏥 Real Data (LIDC)"] if LIDC_AVAILABLE else ["🎮 Demo Mode"],
        horizontal=False
    )
    
    # ========== DEMO MODE ==========
    if data_source == "🎮 Demo Mode":
        st.info("Demo Mode enabled - using simulated CT scan and predictions")
        
        if st.button("🔄 Generate New Demo Scan", use_container_width=True):
            volume = simulate_3d_ctscan(height=256, width=256, depth=64)
            process_scan(volume)
            st.rerun()
        
        if st.button("▶️ Run Analysis", use_container_width=True):
            if st.session_state.volume is None:
                volume = get_cached_sample_scan()
                process_scan(volume)
            st.rerun()
    
    # ========== REAL DATA MODE ==========
    elif data_source == "🏥 Real Data (LIDC)":
        st.info("🏥 Real Data Mode - LIDC-IDRI clinical data with proper lung windowing (W1600 L-600)")
        
        if not RECONSTRUCTION_AVAILABLE:
            st.error("⚠️ Reconstruction module not available. Ensure reconstruction.py exists.")
        else:
            try:
                from reconstruction import find_dicom_series
                
                # Auto-discover all LIDC series
                available_series = []
                
                # Check for TCIA-downloaded data (SeriesInstanceUID directories)
                for item in os.listdir("./sample_data"):
                    item_path = os.path.join("./sample_data", item)
                    if os.path.isdir(item_path):
                        # Check if this dir or subdirs contain DICOM files
                        dcm_files = list(Path(item_path).rglob("*.dcm"))
                        if dcm_files:
                            num_slices = len(dcm_files)
                            patient_name = item
                            if len(item) > 30:  # Likely a UID
                                patient_name = "Real LIDC (TCIA)"
                            available_series.append({
                                'name': f"{patient_name} ({num_slices} slices)",
                                'path': item_path,
                                'slices': num_slices
                            })
                
                if not available_series:
                    st.warning("""
                        ⚠️ No LIDC data found in ./sample_data
                        
                        The real 133-slice LIDC-IDRI-0001 data is downloading...
                        Check back in a moment, or run manually:
                        ```bash
                        python download_lidc_data.py --num-patients 5
                        ```
                    """)
                else:
                    # Series selector
                    series_names = [s['name'] for s in available_series]
                    selected_idx = st.selectbox(
                        "📊 Available Series",
                        range(len(series_names)),
                        format_func=lambda i: series_names[i],
                        key="real_data_series"
                    )
                    
                    selected_series = available_series[selected_idx]
                    st.caption(f"📁 Path: `{selected_series['path']}`")
                    
                    # Windowing options
                    col_w1, col_w2 = st.columns(2)
                    with col_w1:
                        window_preset = st.radio(
                            "🔍 Window Preset",
                            options=['lung', 'mediastinum', 'bone'],
                            format_func=lambda x: {'lung': 'Lung (W1600 L-600)', 
                                                    'mediastinum': 'Mediastinum',
                                                    'bone': 'Bone'}[x],
                            key="window_preset"
                        )
                    
                    # Load button
                    if st.button("📂 Load & Reconstruct 3D", use_container_width=True):
                        with st.spinner(f"🔄 Reconstructing {selected_series['slices']} slices..."):
                            try:
                                from reconstruction import reconstruct_3d_volume
                                
                                volume, slices, metadata = reconstruct_3d_volume(
                                    selected_series['path'],
                                    window_preset=window_preset
                                )
                                
                                # Update session state
                                st.session_state.patient_id = metadata.get('PatientID', 'LIDC')
                                st.session_state.scan_timestamp = datetime.now()
                                st.session_state.lidc_metadata = metadata
                                
                                # Process volume with detection
                                process_scan(volume)
                                
                                st.success(f"✅ Loaded {metadata.get('PatientID', 'Patient')} - {selected_series['slices']} slices")
                                st.balloons()
                                st.rerun()
                                
                            except Exception as e:
                                st.error(f"❌ Error loading DICOM: {str(e)}")
                                logger.exception(e)
                    
                    # Display metadata
                    if "lidc_metadata" in st.session_state and st.session_state.lidc_metadata:
                        with st.expander("📋 DICOM Metadata"):
                            meta = st.session_state.lidc_metadata
                            
                            col_m1, col_m2 = st.columns(2)
                            with col_m1:
                                st.text(f"Patient: {meta.get('PatientID', 'N/A')}")
                                st.text(f"Age: {meta.get('PatientAge', 'N/A')}")
                                st.text(f"Sex: {meta.get('PatientSex', 'N/A')}")
                            
                            with col_m2:
                                st.text(f"Study: {meta.get('StudyDate', 'N/A')}")
                                st.text(f"Slices: {meta.get('num_slices', 'N/A')}")
                                st.text(f"Pixel Spacing: {meta.get('PixelSpacing', 'N/A')}")
                                st.text(f"Slice Thickness: {meta.get('SliceThickness', 'N/A')}")
        
            except Exception as e:
                st.error(f"Error in Real Data Mode: {str(e)}")
                logger.exception(e)
    
    st.markdown("---")
    
    st.markdown("---")
    
    # Patient information
    st.subheader("👤 Patient Info")
    patient_id = st.text_input("Patient ID", value=st.session_state.patient_id, key="patient_id_input")
    st.session_state.patient_id = patient_id
    
    if st.session_state.scan_timestamp:
        st.text(f"Scan Time: {st.session_state.scan_timestamp.strftime('%Y-%m-%d %H:%M:%S')}")
    
    st.markdown("---")
    
    # Download report
    if st.session_state.volume is not None:
        st.subheader("📊 Report")
        
        if st.button("✓ Mark as Reviewed", use_container_width=True):
            st.success("Case marked as reviewed by radiologist")
        
        if st.button("📥 Download Report", use_container_width=True):
            report_text = f"""
DEEPLUNGD 3D - ANALYSIS REPORT
==============================

Patient ID: {st.session_state.patient_id or 'N/A'}
Scan Time: {st.session_state.scan_timestamp.strftime('%Y-%m-%d %H:%M:%S') if st.session_state.scan_timestamp else 'N/A'}

FINDINGS:
---------
Risk Score: {st.session_state.risk_score:.1f}%
Nodules Detected: {len(st.session_state.nodules)}

CLINICAL RECOMMENDATION:
{get_clinical_recommendation(st.session_state.risk_score)}

Generated by DeepLung 3D v1.0
            """
            st.download_button(
                label="💾 Download TXT Report",
                data=report_text,
                file_name=f"deeplung_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
                mime="text/plain"
            )


# ============================================================================
# MAIN CONTENT AREA
# ============================================================================

if st.session_state.volume is None:
    # No scan loaded yet
    st.info("👈 Use sidebar to load or generate a CT scan to begin analysis")
    
    # Show welcome info
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("""
        ### 🔬 About DeepLung 3D
        
        DeepLung 3D is an AI-powered system for:
        - **Automated nodule detection** in CT scans
        - **Risk stratification** using advanced algorithms
        - **Explainable AI** with heatmap visualizations
        - **Clinical decision support** for radiologists
        
        """)
    
    with col2:
        st.markdown("""
        ### ⚡ Key Features
        
        ✓ DICOM file support  
        ✓ Real-time analysis  
        ✓ Grad-CAM explainability  
        ✓ Clinical recommendations  
        ✓ Emergency alerts  
        ✓ Demo mode for testing  
        """)

else:
    # Scan is loaded - show analysis
    
    # Emergency alert if needed
    display_emergency_alert(st.session_state.risk_score)
    
    # Main content tabs
    tab1, tab2, tab3, tab4, tab5 = st.tabs(["📺 Scan Viewer", "🧠 Explainability", "📊 Risk Analysis", "🩺 Clinical", "🎬 Video Player"])
    
    # ======================================================================
    # TAB 1: SCAN VIEWER
    # ======================================================================
    with tab1:
        st.subheader("Interactive Slice Viewer")
        
        volume = st.session_state.volume
        heatmap_3d = st.session_state.heatmap_3d
        
        col1, col2 = st.columns([3, 1])
        
        with col2:
            # Controls
            axis = st.radio("View Axis", options=[2, 1, 0], format_func=lambda x: ["Axial", "Coronal", "Sagittal"][2-x])
            max_slices = volume.shape[axis]
            
            slice_idx = st.slider(
                "Slice Index",
                min_value=0,
                max_value=max_slices - 1,
                value=min(st.session_state.slice_index, max_slices - 1),
                step=1
            )
            
            st.session_state.slice_index = slice_idx
            
            # Overlay options
            st.markdown("**Overlay Options**")
            show_heatmap = st.checkbox("Show Heatmap", value=True)
            show_bboxes = st.checkbox("Show Nodule Boxes", value=True)
            heatmap_alpha = st.slider("Heatmap Opacity", 0.0, 1.0, 0.6)
            
            # Display options
            st.markdown("**Display Options**")
            brightness = st.slider("🔆 Brightness", -0.3, 0.3, 0.0, 0.05)
            contrast = st.slider("📊 Contrast", 0.5, 2.0, 1.0, 0.1)
        
        with col1:
            # Extract slice
            ct_slice = get_slice(volume, slice_idx, axis=axis)
            
            # Only normalize if not already in [0, 1] range (real LIDC data is pre-windowed)
            if ct_slice.min() < 0 or ct_slice.max() > 1.5:
                ct_slice = normalize_volume(ct_slice)
            
            # Apply brightness and contrast adjustments
            ct_slice_display = np.clip(ct_slice * contrast + brightness, 0, 1)
            
            # Build visualization
            viz_slice = ct_slice_display.copy()
            
            # Add heatmap overlay
            if show_heatmap and heatmap_3d is not None:
                hm_slice = get_slice(heatmap_3d, slice_idx, axis=axis)
                viz_slice = overlay_heatmap_on_slice(ct_slice_display, hm_slice, alpha=heatmap_alpha, colormap='hot')
            
            # Add bounding boxes
            if show_bboxes and st.session_state.nodules:
                bboxes_to_draw = []
                
                for nodule in st.session_state.nodules:
                    bbox_dict = get_nodule_bounding_boxes(nodule)
                    
                    # Select appropriate bbox based on axis
                    if axis == 2:
                        bbox = bbox_dict['xy']
                    elif axis == 1:
                        bbox = bbox_dict['xz']
                    else:
                        bbox = bbox_dict['yz']
                    
                    bboxes_to_draw.append(bbox)
                
                if bboxes_to_draw:
                    viz_slice = draw_bounding_boxes(viz_slice, bboxes_to_draw)
            
            # Display with enhanced settings
            fig, ax = plt.subplots(figsize=(12, 12), dpi=100)
            fig.patch.set_facecolor('black')
            ax.set_facecolor('black')
            
            if len(viz_slice.shape) == 3:
                # RGB heatmap overlay
                ax.imshow(np.clip(viz_slice, 0, 1), cmap='gray', interpolation='bilinear')
            else:
                # Grayscale CT image
                ax.imshow(np.clip(viz_slice, 0, 1), cmap='gray', interpolation='bilinear', vmin=0, vmax=1)
            
            ax.set_title(f"CT Scan - {['Axial', 'Coronal', 'Sagittal'][2-axis]} View (Slice {slice_idx}/{max_slices-1})", 
                        fontsize=16, fontweight='bold', color='white', pad=15)
            ax.axis('off')
            
            st.pyplot(fig, use_container_width=True)
            
            # Slice info
            st.metric("Slice Depth", f"{slice_idx} / {max_slices - 1}")
    
    # ======================================================================
    # TAB 2: EXPLAINABILITY
    # ======================================================================
    with tab2:
        st.subheader("🔍 Model Explainability - Why was this case flagged?")
        
        engine = get_explainability_engine()
        feature_importance = engine.generate_feature_importance(volume, st.session_state.nodules)
        
        if not st.session_state.nodules:
            st.info("✓ No nodules detected in this scan")
        else:
            for i, explanation in enumerate(feature_importance, 1):
                st.markdown(f"**Nodule #{i}**")
                
                col1, col2 = st.columns(2)
                
                with col1:
                    st.metric("Size (mm)", explanation['size_mm'])
                    st.metric("Density", explanation['density'])
                
                with col2:
                    st.metric("Irregularity", explanation['irregularity'])
                    st.metric("Risk Score", explanation['risk_score'])
                
                st.markdown("**Contributing Factors:**")
                for factor in explanation['factors']:
                    st.write(f"• {factor}")
                
                st.markdown("---")
        
        # Heatmap visualization
        st.markdown("### Attention Heatmap")
        st.info("Red regions indicate areas the model focused on for detection")
        
        if st.session_state.heatmap_3d is not None:
            hm_slice = get_slice(st.session_state.heatmap_3d, 
                                st.session_state.slice_index, axis=2)
            
            fig, ax = plt.subplots(figsize=(8, 8))
            im = ax.imshow(hm_slice, cmap='hot')
            ax.set_title("Model Attention Heatmap", fontsize=12, fontweight='bold')
            ax.axis('off')
            plt.colorbar(im, ax=ax, label='Attention Score')
            
            st.pyplot(fig, use_container_width=True)
    
    # ======================================================================
    # TAB 3: RISK ANALYSIS
    # ======================================================================
    with tab3:
        st.subheader("📊 Risk Score Analysis")
        
        # Large risk gauge
        col1, col2 = st.columns([2, 1])
        
        with col1:
            # Create circular gauge
            risk_value = st.session_state.risk_score
            
            fig, ax = plt.subplots(figsize=(8, 8), subplot_kw=dict(projection='polar'))
            
            theta = np.linspace(0, np.pi, 100)
            
            # Draw background arcs
            low_end = 30
            med_end = 70
            
            # Green arc (low risk)
            theta_low = np.linspace(0, (low_end/100) * np.pi, 50)
            ax.plot(theta_low, [1]*len(theta_low), 'g-', linewidth=15, alpha=0.6)
            
            # Yellow arc (medium risk)
            theta_med = np.linspace((low_end/100) * np.pi, (med_end/100) * np.pi, 50)
            ax.plot(theta_med, [1]*len(theta_med), color='orange', linewidth=15, alpha=0.6)
            
            # Red arc (high risk)
            theta_high = np.linspace((med_end/100) * np.pi, np.pi, 50)
            ax.plot(theta_high, [1]*len(theta_high), 'r-', linewidth=15, alpha=0.6)
            
            # Draw needle
            needle_angle = (risk_value / 100) * np.pi
            ax.plot([needle_angle, needle_angle], [0, 1.2], 'k-', linewidth=3)
            ax.plot(needle_angle, 1.1, 'ko', markersize=12)
            
            ax.set_ylim(0, 1.3)
            ax.set_theta_offset(np.pi)
            ax.set_theta_direction(-1)
            ax.set_xticks([0, np.pi/2, np.pi])
            ax.set_xticklabels(['100%', '50%', '0%'])
            ax.set_yticks([])
            ax.set_title("Risk Score Gauge", fontsize=14, fontweight='bold', pad=20)
            
            st.pyplot(fig, use_container_width=True)
        
        with col2:
            display_risk_card(risk_value)
        
        # Nodule details table
        st.markdown("### Detected Nodules")
        
        if st.session_state.nodules:
            data = []
            for i, nodule in enumerate(st.session_state.nodules, 1):
                data.append({
                    "ID": i,
                    "Location": f"({nodule.center[0]}, {nodule.center[1]}, {nodule.center[2]})",
                    "Size (mm)": f"{nodule.size:.1f}",
                    "Density": f"{nodule.density*100:.0f}%",
                    "Irregularity": f"{nodule.irregularity*100:.0f}%",
                    "Risk Score": f"{nodule.risk_score:.1f}%"
                })
            
            st.dataframe(data, use_container_width=True)
        else:
            st.success("✓ No nodules detected")
    
    # ======================================================================
    # TAB 4: CLINICAL DECISION
    # ======================================================================
    with tab4:
        st.subheader("🩺 Clinical Decision Support")
        
        engine = get_explainability_engine()
        level, explanation, urgency = engine.get_recommendation_explanation(st.session_state.risk_score)
        
        # Display recommendation
        if "LOW" in level:
            st.markdown(f'<div class="risk-low"><h3>{level}</h3></div>', unsafe_allow_html=True)
        elif "MEDIUM" in level:
            st.markdown(f'<div class="risk-medium"><h3>{level}</h3></div>', unsafe_allow_html=True)
        else:
            st.markdown(f'<div class="risk-high"><h3>{level}</h3></div>', unsafe_allow_html=True)
        
        st.markdown("**Clinical Findings:**")
        for finding in explanation:
            st.write(f"• {finding}")
        
        st.markdown("---")
        
        # Recommendation
        recommendation = get_clinical_recommendation(st.session_state.risk_score)
        st.markdown(f"### 🎯 Recommendation")
        st.info(recommendation)
        
        # Urgency level
        col1, col2 = st.columns(2)
        
        with col1:
            st.metric("Urgency Level", urgency)
        
        with col2:
            if st.session_state.risk_score > 85:
                st.error("⚠️ ESCALATE TO SENIOR RADIOLOGIST")
            elif st.session_state.risk_score > 70:
                st.warning("⚠️ Requires specialist review")
            else:
                st.success("✓ Can be handled in standard workflow")
        
        st.markdown("---")
        
        # Next steps
        st.markdown("### 📋 Suggested Next Steps")
        
        if st.session_state.risk_score < 30:
            steps = [
                "Continue routine screening protocol",
                "Schedule next annual exam",
                "No intervention required at this time"
            ]
        elif st.session_state.risk_score < 70:
            steps = [
                "Schedule follow-up CT imaging in 3-6 months",
                "Prepare for multidisciplinary case review",
                "Consider PET-CT based on clinical presentation",
                "Document findings in patient record"
            ]
        else:
            steps = [
                "URGENT: Initiate immediate specialist consultation",
                "Consider bronchoscopic or image-guided biopsy",
                "Arrange urgent PET-CT if not contraindicated",
                "Contact attending radiologist immediately",
                "Prepare surgical consultation if indicated"
            ]
        
        for step in steps:
            st.write(f"✓ {step}")
    
    # ======================================================================
    # TAB 5: VIDEO PLAYER
    # ======================================================================
    with tab5:
        st.subheader("🎬 Smooth Video Playback")
        st.info("Convert CT scan to smooth MP4 video for better visualization")
        
        series_list = find_all_dicom_series()
        
        if not series_list:
            st.error("❌ No DICOM series found in ./sample_data")
        else:
            # Series selector
            series_names = [f"{Path(s[1]).parent.name} ({s[2]} slices)" for s in series_list]
            selected_idx = st.selectbox(
                "Select DICOM Series to Convert",
                range(len(series_names)),
                format_func=lambda i: series_names[i],
                key="video_series_selector"
            )
            
            selected_series_path = series_list[selected_idx][1]
            st.caption(f"📁 Path: `{selected_series_path}`")
            
            # Video settings
            st.markdown("### ⚙️ Video Settings")
            
            col_speed, col_window = st.columns(2)
            
            with col_speed:
                fps = st.slider("Playback Speed (fps)", min_value=5, max_value=60, value=15, step=1)
            
            with col_window:
                window_preset = st.selectbox(
                    "Window Preset",
                    options=['lung', 'mediastinum', 'bone'],
                    format_func=lambda x: {
                        'lung': 'Lung (W1600 L-600)',
                        'mediastinum': 'Mediastinum (W400 L40)',
                        'bone': 'Bone (W2000 L400)'
                    }[x],
                    key="video_window_preset"
                )
            
            window_settings = {
                'lung': (1600, -600),
                'mediastinum': (400, 40),
                'bone': (2000, 400),
            }
            
            w, l = window_settings[window_preset]
            
            # Manual adjustments
            col_w, col_l = st.columns(2)
            with col_w:
                w = st.number_input("Window Width", value=w, step=100, key="video_window_width")
            with col_l:
                l = st.number_input("Window Level", value=l, step=50, key="video_window_level")
            
            # Display adjustments
            col_brightness, col_contrast = st.columns(2)
            with col_brightness:
                brightness = st.slider("Brightness", -0.5, 0.5, 0.0, 0.05, key="video_brightness")
            with col_contrast:
                contrast = st.slider("Contrast", 0.3, 3.0, 1.0, 0.1, key="video_contrast")
            
            # Create video button
            if st.button("🎥 Generate & Play Video", use_container_width=True, key="generate_video_btn"):
                with st.spinner("Loading DICOM files..."):
                    volume, slices = load_dicom_series(selected_series_path)
                
                if volume is None:
                    st.error("Failed to load DICOM series")
                else:
                    st.success(f"✅ Loaded {volume.shape[0]} slices")
                    
                    with st.spinner(f"🎬 Creating video ({volume.shape[0]} frames @ {fps} fps)..."):
                        # Create videos directory if it doesn't exist
                        os.makedirs("./videos", exist_ok=True)
                        
                        # Create persistent video file
                        video_file = f"./videos/ct_video_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4"
                        
                        try:
                            create_video_from_slices(
                                volume,
                                video_file,
                                fps=fps,
                                window=w,
                                level=l,
                                brightness=brightness,
                                contrast=contrast
                            )
                            
                            st.success(f"✅ Video encoded successfully!")
                            
                            # Read and store in session state
                            with open(video_file, 'rb') as f:
                                video_data = f.read()
                            
                            if len(video_data) < 1000:
                                st.error(f"⚠️ Video file is too small ({len(video_data)} bytes)")
                            else:
                                st.session_state.video_data = video_data
                                st.session_state.video_path = video_file
                                
                                # Store metadata
                                st.session_state.video_metadata = {
                                    'slices': volume.shape[0],
                                    'width': volume.shape[2],
                                    'height': volume.shape[1],
                                    'fps': fps,
                                    'window': w,
                                    'level': l,
                                    'filename': Path(selected_series_path).parent.name,
                                    'file_size': len(video_data)
                                }
                                
                                st.success(f"✅ Video ready! ({len(video_data) / 1024 / 1024:.2f} MB)")
                        
                        except Exception as e:
                            st.error(f"❌ Error creating video: {e}")
                            logger.exception(e)
            
            # Display video if available
            if st.session_state.video_data:
                metadata = st.session_state.video_metadata
                
                st.markdown("---")
                st.markdown("### 📋 Series Information")
                
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    st.metric("Total Slices", metadata['slices'])
                with col2:
                    st.metric("FPS", metadata['fps'])
                with col3:
                    st.metric("Window", f"W{metadata['window']}")
                with col4:
                    st.metric("Level", f"L{metadata['level']}")
                
                st.markdown("---")
                st.markdown("### 🎬 Video Player")
                
                try:
                    if st.session_state.video_data and len(st.session_state.video_data) > 10000:
                        st.video(st.session_state.video_data, format="video/mp4")
                        st.info("✅ Use the player controls above to play, pause, and scrub through the video")
                    else:
                        st.warning("⚠️ Video data is invalid. Please regenerate.")
                except Exception as e:
                    st.error(f"Error displaying video: {e}")
                    logger.exception(e)
                
                # Video stats
                st.markdown("### 📊 Video Stats")
                
                col_info1, col_info2 = st.columns(2)
                
                with col_info1:
                    st.write(f"**Resolution:** {metadata['width']} × {metadata['height']} px")
                    st.write(f"**Total Frames:** {metadata['slices']}")
                
                with col_info2:
                    duration_sec = metadata['slices'] / metadata['fps']
                    st.write(f"**Duration:** {duration_sec:.1f} seconds")
                    st.write(f"**File Size:** {metadata['file_size'] / 1024 / 1024:.2f} MB")
                
                # Download button
                st.download_button(
                    label="📥 Download Video (MP4)",
                    data=st.session_state.video_data,
                    file_name=f"ct_scan_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4",
                    mime="video/mp4",
                    use_container_width=True
                )

st.markdown("---")
st.markdown("<p style='text-align: center; color: #999;'>DeepLung 3D v1.0 | Hackathon Edition | Do not use for real clinical decisions</p>", unsafe_allow_html=True)
