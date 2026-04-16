"""
Explainability module for DeepLung 3D.
Implements Grad-CAM and heatmap visualization for model interpretability.
"""

import numpy as np
from scipy import ndimage
from scipy.ndimage import gaussian_filter
import cv2


class ExplainabilityEngine:
    """
    Generates explainable visualizations for nodule detection.
    Simulates Grad-CAM and attention heatmaps.
    """
    
    def __init__(self):
        self.heatmap_method = 'simulated_gradcam'
    
    def generate_heatmap_3d(self, volume, nodules, method='gaussian'):
        """
        Generate 3D attention heatmap for detected nodules.
        
        Args:
            volume: 3D CT scan (normalized [0, 1])
            nodules: List of detected Nodule objects
            method: 'gaussian' or 'gradcam'
            
        Returns:
            3D heatmap array (same shape as volume)
        """
        heatmap = np.zeros_like(volume)
        
        for nodule in nodules:
            # Generate Gaussian blob around each nodule
            nodule_heatmap = self._create_nodule_heatmap(
                volume.shape,
                nodule.center,
                nodule.radius * 2,  # Expand for visibility
                nodule.risk_score / 100  # Weight by risk
            )
            
            # Combine heatmaps
            heatmap = np.maximum(heatmap, nodule_heatmap)
        
        # Normalize
        if heatmap.max() > 0:
            heatmap = heatmap / heatmap.max()
        
        return heatmap
    
    def _create_nodule_heatmap(self, shape, center, sigma, intensity):
        """
        Create Gaussian heatmap centered on nodule.
        
        Args:
            shape: Shape of output heatmap
            center: (x, y, z) center coordinates
            sigma: Standard deviation for Gaussian
            intensity: Peak intensity (0-1)
            
        Returns:
            3D heatmap
        """
        heatmap = np.zeros(shape)
        
        x, y, z = int(center[0]), int(center[1]), int(center[2])
        
        # Check bounds
        if not (0 <= x < shape[0] and 0 <= y < shape[1] and 0 <= z < shape[2]):
            return heatmap
        
        # Create Gaussian blob
        x_coords = np.arange(shape[0]) - x
        y_coords = np.arange(shape[1]) - y
        z_coords = np.arange(shape[2]) - z
        
        # 3D grid
        x_grid, y_grid, z_grid = np.meshgrid(x_coords, y_coords, z_coords, indexing='ij')
        
        # Gaussian
        distance = np.sqrt(x_grid**2 + y_grid**2 + z_grid**2)
        heatmap = intensity * np.exp(-(distance**2) / (2 * sigma**2))
        
        return heatmap
    
    def get_slice_heatmap(self, heatmap_3d, slice_idx, axis=2):
        """
        Extract 2D heatmap slice from 3D heatmap.
        
        Args:
            heatmap_3d: 3D heatmap
            slice_idx: Index of slice
            axis: Axis to slice along
            
        Returns:
            2D heatmap
        """
        if axis == 0:
            return heatmap_3d[slice_idx, :, :]
        elif axis == 1:
            return heatmap_3d[:, slice_idx, :]
        elif axis == 2:
            return heatmap_3d[:, :, slice_idx]
        else:
            raise ValueError("axis must be 0, 1, or 2")
    
    def generate_attention_regions(self, heatmap, threshold=0.3):
        """
        Extract regions of high attention from heatmap.
        
        Args:
            heatmap: 2D or 3D heatmap
            threshold: Attention threshold
            
        Returns:
            Binary mask of attention regions
        """
        attention_mask = (heatmap > threshold).astype(np.float32)
        
        # Apply morphological closing to connect nearby regions
        if len(attention_mask.shape) == 2:
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
            attention_mask = cv2.morphologyEx(
                (attention_mask * 255).astype(np.uint8),
                cv2.MORPH_CLOSE,
                kernel
            ) / 255.0
        
        return attention_mask
    
    def generate_feature_importance(self, volume, nodules):
        """
        Generate feature importance scores for explainability.
        
        Args:
            volume: 3D CT scan
            nodules: List of detected nodules
            
        Returns:
            Dict of explanation items
        """
        explanations = []
        
        for nodule in nodules:
            explanation = {
                'nodule_id': id(nodule),
                'location': f"Position ({nodule.center[0]}, {nodule.center[1]}, {nodule.center[2]})",
                'size_mm': f"{nodule.size:.1f} mm",
                'density': f"{nodule.density * 100:.1f}%",
                'irregularity': f"{nodule.irregularity * 100:.1f}%",
                'risk_score': f"{nodule.risk_score:.1f}%",
                'factors': self._generate_risk_factors(nodule)
            }
            explanations.append(explanation)
        
        return explanations
    
    def _generate_risk_factors(self, nodule):
        """Generate human-readable risk factors."""
        factors = []
        
        # Size factor
        if nodule.size > 20:
            factors.append(f"🔴 Nodule size ({nodule.size:.1f} mm) exceeds typical threshold")
        elif nodule.size > 10:
            factors.append(f"🟡 Moderate nodule size ({nodule.size:.1f} mm)")
        else:
            factors.append(f"🟢 Small nodule ({nodule.size:.1f} mm)")
        
        # Density factor
        if nodule.density > 0.7:
            factors.append(f"🔴 High density ({nodule.density * 100:.0f}%) suggests solid composition")
        elif nodule.density > 0.5:
            factors.append(f"🟡 Medium density ({nodule.density * 100:.0f}%)")
        else:
            factors.append(f"🟢 Low density ({nodule.density * 100:.0f}%) - likely benign")
        
        # Shape factor
        if nodule.irregularity > 0.6:
            factors.append(f"🔴 Highly irregular edges detected ({nodule.irregularity * 100:.0f}%)")
        elif nodule.irregularity > 0.4:
            factors.append(f"🟡 Moderately irregular borders")
        else:
            factors.append(f"🟢 Regular, smooth edges")
        
        # Confidence factor
        if nodule.confidence > 0.8:
            factors.append(f"✓ High detection confidence")
        else:
            factors.append(f"⚠ Moderate detection confidence")
        
        return factors
    
    def get_recommendation_explanation(self, risk_score):
        """
        Generate explanation for clinical recommendation.
        
        Args:
            risk_score: Overall risk score (0-100)
            
        Returns:
            Tuple of (level, explanation, urgency)
        """
        if risk_score < 30:
            return (
                "LOW RISK",
                [
                    "No significant nodules detected",
                    "Findings consistent with normal imaging",
                    "Standard follow-up protocol recommended"
                ],
                "Routine"
            )
        elif risk_score < 70:
            return (
                "MEDIUM RISK",
                [
                    "Indeterminate nodule(s) detected",
                    "Characteristics warrant further evaluation",
                    "Follow-up imaging in 3-6 months recommended",
                    "Consider multidisciplinary review"
                ],
                "Standard"
            )
        else:
            return (
                "HIGH RISK",
                [
                    "Highly suspicious nodule(s) detected",
                    "Morphology and density concerning for malignancy",
                    "Urgent intervention recommended",
                    "Consider immediate biopsy or additional imaging"
                ],
                "URGENT"
            )


class GradCAMGenerator:
    """
    Generates Grad-CAM visualizations (simplified version for hackathon).
    In production, this would use actual network gradients.
    """
    
    @staticmethod
    def generate_gradcam(volume, nodule_location, detection_strength=0.8):
        """
        Generate simplified Grad-CAM heatmap.
        
        Args:
            volume: 3D CT scan
            nodule_location: (x, y, z) center of suspected nodule
            detection_strength: Confidence level (0-1)
            
        Returns:
            3D heatmap
        """
        heatmap = np.zeros_like(volume)
        
        x, y, z = nodule_location
        x, y, z = int(x), int(y), int(z)
        
        # Generate Gaussian-weighted heatmap around location
        sigma = 5
        for i in range(max(0, x - 25), min(volume.shape[0], x + 25)):
            for j in range(max(0, y - 25), min(volume.shape[1], y + 25)):
                for k in range(max(0, z - 25), min(volume.shape[2], z + 25)):
                    dist = np.sqrt((i - x)**2 + (j - y)**2 + (k - z)**2)
                    heatmap[i, j, k] = detection_strength * np.exp(-(dist**2) / (2 * sigma**2))
        
        return heatmap


# Global explainability engine instance
_explainability_engine = None

def get_explainability_engine():
    """Get or create global explainability engine."""
    global _explainability_engine
    if _explainability_engine is None:
        _explainability_engine = ExplainabilityEngine()
    return _explainability_engine
