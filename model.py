"""
Nodule detection module for DeepLung 3D.
Implements mock/simplified 3D CNN for hackathon demo.
For actual deployment, replace with real trained model (like 3D ResNet).
"""

import numpy as np
from scipy import ndimage
from dataclasses import dataclass
from typing import List, Tuple


@dataclass
class Nodule:
    """Detected nodule with properties."""
    center: Tuple[int, int, int]  # (x, y, z) coordinates
    radius: float  # Estimated radius in voxels
    confidence: float  # Detection confidence 0-1
    size: float  # Size in mm (approximated)
    density: float  # Density score 0-1
    irregularity: float  # Shape irregularity 0-1
    risk_score: float  # Risk assessment 0-100


class MockNoduleDetector:
    """
    Simplified 3D nodule detector for hackathon.
    
    In production, this would be replaced with:
    - Pre-trained 3D CNN model (ResNet-50 3D, etc.)
    - ONNX runtime or TensorRT for inference
    - Proper post-processing (NMS, etc.)
    """
    
    def __init__(self):
        self.min_nodule_size = 2  # mm
        self.max_nodule_size = 50  # mm
    
    def detect(self, volume, lung_mask=None):
        """
        Detect nodules in CT volume.
        
        Args:
            volume: Normalized 3D CT scan [0, 1]
            lung_mask: Binary lung mask (optional)
            
        Returns:
            List of Nodule objects
        """
        # Mock detection using intensity peaks
        nodules = self._find_candidate_nodules(volume, lung_mask)
        
        # Filter and score candidates
        nodules = self._filter_candidates(nodules, volume)
        
        return nodules
    
    def _find_candidate_nodules(self, volume, lung_mask=None):
        """Find potential nodule candidates using local maxima."""
        # Apply Gaussian filter for smoothing
        smoothed = ndimage.gaussian_filter(volume, sigma=2.0)
        
        # Find local maxima
        local_max = ndimage.maximum_filter(smoothed, size=5)
        is_local_max = (smoothed == local_max)
        
        # Threshold for bright regions (potential nodules)
        threshold = np.percentile(smoothed, 90)
        candidates = is_local_max & (smoothed > threshold)
        
        # Apply lung mask if provided
        if lung_mask is not None:
            candidates = candidates & (lung_mask > 0)
        
        # Get coordinates of candidates
        coords = np.where(candidates)
        
        nodules = []
        
        for i in range(len(coords[0])):
            x, y, z = coords[0][i], coords[1][i], coords[2][i]
            
            # Estimate nodule size/radius
            region = self._extract_region(volume, (x, y, z), window_size=15)
            radius = self._estimate_radius(region)
            
            # Create nodule object
            nodule = Nodule(
                center=(x, y, z),
                radius=radius,
                confidence=float(smoothed[x, y, z]),  # Normalized confidence
                size=radius * 2,  # Approximate mm
                density=float(np.mean(region)) if region is not None else 0.5,
                irregularity=self._measure_irregularity(region),
                risk_score=0.0  # To be computed later
            )
            
            nodules.append(nodule)
        
        return nodules
    
    def _extract_region(self, volume, center, window_size=15):
        """Extract cubic region around center."""
        x, y, z = center
        margin = window_size // 2
        
        x_start = max(0, x - margin)
        x_end = min(volume.shape[0], x + margin + 1)
        y_start = max(0, y - margin)
        y_end = min(volume.shape[1], y + margin + 1)
        z_start = max(0, z - margin)
        z_end = min(volume.shape[2], z + margin + 1)
        
        region = volume[x_start:x_end, y_start:y_end, z_start:z_end]
        
        return region if region.size > 0 else None
    
    def _estimate_radius(self, region):
        """Estimate nodule radius from region."""
        if region is None or region.size == 0:
            return 3.0
        
        # Use region shape as proxy for size
        shape = region.shape
        max_dim = max(shape)
        return float(max_dim) / 2
    
    def _measure_irregularity(self, region):
        """Measure shape irregularity (0=regular, 1=irregular)."""
        if region is None or region.size == 0:
            return 0.5
        
        # Measure variance in intensity as irregularity proxy
        irregularity = float(np.std(region))
        
        # Normalize to [0, 1]
        return min(1.0, irregularity / 0.3)
    
    def _filter_candidates(self, nodules, volume):
        """Filter candidates by size and other criteria."""
        filtered = []
        
        for nodule in nodules:
            # Size filter
            if self.min_nodule_size <= nodule.size <= self.max_nodule_size:
                filtered.append(nodule)
        
        # Sort by confidence
        filtered.sort(key=lambda n: n.confidence, reverse=True)
        
        # Keep top candidates
        return filtered[:5]  # Max 5 nodules per scan
    
    def compute_risk_scores(self, nodules):
        """
        Compute individual risk scores for nodules.
        
        Args:
            nodules: List of Nodule objects
            
        Returns:
            List of Nodule objects with updated risk_score
        """
        for nodule in nodules:
            risk = self._compute_nodule_risk(nodule)
            nodule.risk_score = risk
        
        return nodules
    
    def _compute_nodule_risk(self, nodule):
        """
        Compute risk score for single nodule (0-100).
        
        Based on:
        - Size: Larger nodules = higher risk
        - Density: Higher density = higher risk
        - Irregularity: More irregular = higher risk
        - Confidence: Higher detection confidence = higher risk
        """
        # Size component (0-40 points)
        size_risk = min(40, (nodule.size / 50) * 40)
        
        # Density component (0-30 points)
        density_risk = (nodule.density ** 2) * 30
        
        # Irregularity component (0-20 points)
        irregularity_risk = (nodule.irregularity ** 1.5) * 20
        
        # Confidence component (0-10 points)
        confidence_risk = (nodule.confidence ** 2) * 10
        
        total_risk = size_risk + density_risk + irregularity_risk + confidence_risk
        
        return float(np.clip(total_risk, 0, 100))


def compute_overall_risk(nodules):
    """
    Compute overall scan risk from individual nodule risks.
    
    Uses maximum likelihood approach: highest nodule risk drives overall risk.
    
    Args:
        nodules: List of Nodule objects
        
    Returns:
        Overall risk score (0-100)
    """
    if not nodules:
        return 0.0
    
    # Use max risk as overall (conservative approach)
    max_risk = max(n.risk_score for n in nodules)
    
    # Add small penalty for multiple nodules
    if len(nodules) > 1:
        max_risk = min(100, max_risk + len(nodules) * 3)
    
    return float(max_risk)


def get_nodule_bounding_boxes(nodule, scale_factor=1.0):
    """
    Get 2D bounding boxes for nodule on different slice orientations.
    
    Args:
        nodule: Nodule object
        scale_factor: Scaling factor for radius
        
    Returns:
        Dict with bbox for each axis
    """
    x, y, z = nodule.center
    r = nodule.radius * scale_factor
    
    bboxes = {
        'xy': (
            max(0, int(y - r)), max(0, int(x - r)),
            int(y + r), int(x + r)
        ),
        'xz': (
            max(0, int(z - r)), max(0, int(x - r)),
            int(z + r), int(x + r)
        ),
        'yz': (
            max(0, int(z - r)), max(0, int(y - r)),
            int(z + r), int(y + r)
        ),
    }
    
    return bboxes


# Global detector instance
_detector = None

def get_detector():
    """Get or create global detector instance."""
    global _detector
    if _detector is None:
        _detector = MockNoduleDetector()
    return _detector
