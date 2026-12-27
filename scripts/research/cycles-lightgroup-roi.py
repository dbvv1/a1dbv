"""Measure a convex pixel region in a Blender Cycles scene-linear, multipart-free EXR.

Usage: python cycles-lightgroup-roi.py all.exr --roi '0,0;.5,0;.5,.5;0,.5'
Optional: --drop CoolCard,Lamp1 --off actually-disabled.exr
Requires numpy and OpenEXR>=3.3 (tested on 3.5.5). Coordinates normalized, top-left.
"""
import argparse
import json

import numpy as np
import OpenEXR


def polygon_mask(spec, h, w):
    vertices = np.array([list(map(float, pair.split(','))) for pair in spec.split(';')])
    if (vertices.ndim != 2 or vertices.shape[1] != 2 or len(vertices) < 3
            or not np.isfinite(vertices).all() or (vertices < 0).any() or (vertices > 1).any()):
        raise ValueError("ROI needs at least three normalized xy pairs")
    x, y = np.meshgrid((np.arange(w) + 0.5) / w, (np.arange(h) + 0.5) / h)
    half_planes = []
    for (x0, y0), (x1, y1) in zip(vertices, np.roll(vertices, -1, axis=0)):
        side = (x1 - x0) * (vertices[:, 1] - y0) - (y1 - y0) * (vertices[:, 0] - x0)
        if side.max() > 1e-12 and side.min() < -1e-12:
            raise ValueError("ROI must be a convex polygon in border order")
        half_planes.append((x1 - x0) * (y - y0) - (y1 - y0) * (x - x0))
    x0, y0 = vertices.T
    if abs(float(x0 @ np.roll(y0, -1) - y0 @ np.roll(x0, -1))) < 1e-12:
        raise ValueError("ROI has zero area")
    half = np.array(half_planes)
    mask = np.all(half >= -1e-12, axis=0) | np.all(half <= 1e-12, axis=0)
    if not mask.any():
        raise ValueError("ROI contains no pixel centers")
    return mask


def read_roi(path, layer, roi):
    f = OpenEXR.File(path)
    if len(f.parts) != 1:
        raise ValueError("Use a single-part multilayer EXR")
    ch = f.channels()
    root = layer + '.Combined'
    if root not in ch:
        raise ValueError("No Combined RGB in the selected layer")
    h, w = ch[root].pixels.shape[:2]
    mask = polygon_mask(roi, h, w)
    def values(k):
        a = ch[k].pixels
        if a.ndim != 3 or a.shape[:2] != (h, w) or a.shape[2] < 3:
            raise ValueError("Mismatched RGB channel: " + k)
        data = a[mask, :3].astype(np.float64)
        if not np.isfinite(data).all():
            raise ValueError("Non-finite RGB in ROI: " + k)
        return data
    groups = {k[len(root)+1:]: values(k) for k in ch if k.startswith(root + '_')}
    return (w, h), values(root), groups


def mean_y(rgb):
    return float(rgb.mean(axis=0) @ np.array([0.2126, 0.7152, 0.0722]))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('exr')
    p.add_argument('--roi', required=True)
    p.add_argument('--layer', default='ViewLayer')
    p.add_argument('--drop', default='')
    p.add_argument('--off')
    args = p.parse_args()
    if bool(args.drop) != bool(args.off):
        p.error("--drop and --off must be supplied together")
    try:
        size, combined, groups = read_roi(args.exr, args.layer, args.roi)
        if not groups:
            raise ValueError("No Combined_<LightGroup> passes")
        full = mean_y(combined)
        result = {'size': size, 'pixels': len(combined), 'combined_Y': full,
                  'group_Y': {k: mean_y(v) for k, v in groups.items()},
                  'sum_abs_RGB_mean_error': float(np.abs(combined - sum(groups.values())).mean())}
        if args.off:
            drop = args.drop.split(',')
            if len(drop) != len(set(drop)) or any(k not in groups for k in drop):
                raise ValueError("Missing/duplicate light group in --drop")
            size2, off, _ = read_roi(args.off, args.layer, args.roi)
            if size != size2:
                raise ValueError("The actual-off render has different dimensions")
            result['predicted_off_Y'] = mean_y(combined - sum(groups[k] for k in drop))
            result['actual_off_Y'] = mean_y(off)
        print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    except (RuntimeError, ValueError, OSError) as exc:
        p.error(str(exc))


if __name__ == '__main__':
    main()
