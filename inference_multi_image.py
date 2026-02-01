# required: pip install ultralytics shapely opencv-python sqlalchemy
from ultralytics import YOLO
import numpy as np
from shapely.geometry import Point, Polygon
import json
import cv2
import math
import os

# -------- Helper funcs (unchanged) --------

def bbox_center(bbox):
    x1, y1, x2, y2 = bbox
    return (float((x1 + x2) / 2), float((y1 + y2) / 2))

def mask_to_polygon_resized(mask, target_size):
    h_t, w_t = target_size[1], target_size[0]
    h_m, w_m = mask.shape[:2]
    if (w_m, h_m) != (w_t, h_t):
        mask_uint8 = (mask * 255).astype(np.uint8)
        mask_resized = cv2.resize(mask_uint8, (w_t, h_t), interpolation=cv2.INTER_NEAREST)
    else:
        mask_resized = (mask * 255).astype(np.uint8)

    contours, _ = cv2.findContours(mask_resized, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if len(contours) == 0:
        return []

    contour = max(contours, key=cv2.contourArea)
    pts = contour.squeeze()
    if pts.ndim == 1:
        pts = np.expand_dims(pts, 0)
    poly = Polygon(pts)
    try:
        poly_s = poly.simplify(tolerance=2.0, preserve_topology=True)
    except Exception:
        poly_s = poly
    if poly_s.is_empty:
        return []
    coords = [[int(round(x)), int(round(y))] for x, y in list(poly_s.exterior.coords)]
    return coords

def scale_bbox_to_image(box_xyxy, src_shape, dst_shape):
    w_src, h_src = src_shape
    w_dst, h_dst = dst_shape
    if (w_src, h_src) == (w_dst, h_dst):
        return box_xyxy
    sx = w_dst / w_src
    sy = h_dst / h_src
    x1, y1, x2, y2 = box_xyxy
    return [x1 * sx, y1 * sy, x2 * sx, y2 * sy]

def assign_symbols_to_rooms(rooms, symbols, image_size):
    unassigned = []
    for room in rooms:
        room["symbols"] = []

    for sym in symbols:
        cx, cy = sym["center"]
        p = Point(cx, cy)
        assigned = False
        for room in rooms:
            if room["polygon"] and Polygon(room["polygon"]).contains(p):
                room["symbols"].append({
                    "symbol_id": sym["id"],
                    "symbol_class": sym["class"],
                    "center": [float(cx), float(cy)],
                    "bbox": [float(x) for x in sym["bbox"]],
                    "conf": float(sym.get("conf", 0.0))
                })
                assigned = True
                break
        if not assigned:
            unassigned.append({
                "symbol_id": sym["id"],
                "symbol_class": sym["class"],
                "center": [float(cx), float(cy)],
                "bbox": [float(x) for x in sym["bbox"]],
                "conf": float(sym.get("conf", 0.0))
            })
    return rooms, unassigned

def compute_distances(room):
    symbols = room.get("symbols", [])
    distances = []
    for i in range(len(symbols)):
        for j in range(i + 1, len(symbols)):
            s1 = symbols[i]
            s2 = symbols[j]
            cx1, cy1 = s1["center"]
            cx2, cy2 = s2["center"]
            dist = float(math.hypot(cx1 - cx2, cy1 - cy2))
            distances.append({
                "symbol_1": s1["symbol_id"],
                "symbol_2": s2["symbol_id"],
                "distance_px": dist
            })
    room["distances"] = distances
    return room

def visualize_room_assignments(image_path, rooms, output_path):
    img = cv2.imread(image_path)
    if img is None:
        raise ValueError(f"Image at {image_path} not found.")

    # Generate random color for each room
    import numpy as np
    room_colors = {}
    for room in rooms:
        room_colors[room["room_id"]] = tuple([int(x) for x in np.random.randint(0, 256, size=3)])

    for room in rooms:
        color = room_colors[room["room_id"]]
        if not room["polygon"]:
            continue
        polygon = np.array(room["polygon"], np.int32)
        cv2.polylines(img, [polygon], isClosed=True, color=color, thickness=2)
        # cv2.putText(img, str(room["room_class"]), tuple(polygon[0]), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

        for sym in room.get("symbols", []):
            x1, y1, x2, y2 = map(int, sym["bbox"])
            cv2.rectangle(img, (x1, y1), (x2, y2), color, 2)
            # cv2.putText(img, str(sym["symbol_class"]), (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

    cv2.imwrite(output_path, img)
    print(f"Visualization saved to {output_path}")

# -------- Main pipeline (returns Neo4j-friendly structure) --------

def process_floorplan(image_path, segmentation_model_path, detection_model_path,
                      det_conf_thres=0.3, det_iou_thres=0.5, keep_plot=False,
                      image_id=None,forced_image_id=None):
    """
    Processes single image and returns a dict conforming to:
    {
      "image_id": "...",
      "file_name": "...",
      "width": w, "height": h,
      "rooms": [...],
      "unassigned_symbols": [...]
    }
    Room IDs and Symbol IDs are namespaced with the image_id to be globally unique.
    """
    keep_plot = False
    img = cv2.imread(image_path)
    if img is None:
        raise RuntimeError(f"Unable to read image: {image_path}")
    img_h, img_w = img.shape[:2]
    image_size = (img_w, img_h)

    # generate image_id from filename if not provided
    base_name = os.path.basename(image_path)
    if forced_image_id is not None:
        image_id = forced_image_id
    elif image_id is None:
        name_no_ext = os.path.splitext(base_name)[0]
        # sanitize to simple 'img_<name>' form (replace spaces)
        image_id = f"img_{name_no_ext.replace(' ', '_')}"

    seg_model = YOLO(segmentation_model_path)
    det_model = YOLO(detection_model_path)

    seg_results = seg_model(image_path)[0]
    det_results = det_model(image_path)[0]

    if keep_plot:
        try:
            seg_vis = seg_results.plot()
            det_vis = det_results.plot()
            # keep these temporary and unique per image
            seg_vis_path = f"{image_id}_segmented.jpg"
            det_vis_path = f"{image_id}_detected.jpg"
            cv2.imwrite(seg_vis_path, seg_vis)
            cv2.imwrite(det_vis_path, det_vis)
            print(f"Saved {seg_vis_path} and {det_vis_path}")
        except Exception as e:
            print("Warning: could not save visualization:", e)

    rooms = []
    room_counter = 1

    if getattr(seg_results, "masks", None) is not None:
        masks_data = getattr(seg_results.masks, "data", None)
        if masks_data is not None:
            for mask_tensor, box in zip(masks_data, seg_results.boxes):
                try:
                    mask_np = mask_tensor.cpu().numpy()
                except Exception:
                    mask_np = np.array(mask_tensor)
                polygon = mask_to_polygon_resized(mask_np, image_size)
                cls_idx = int(box.cls) if hasattr(box, "cls") else int(seg_results.boxes.cls[0])
                cls_name = seg_results.names[cls_idx] if seg_results.names else str(cls_idx)
                rooms.append({
                    "room_id": f"{image_id}_room_{room_counter}",
                    "room_class": cls_name,
                    "polygon": polygon,
                    "symbols": [],
                    "distances": []
                })
                room_counter += 1
        else:
            mask_xy = getattr(seg_results.masks, "xy", None)
            if mask_xy is not None:
                for poly_xy, box in zip(mask_xy, seg_results.boxes):
                    try:
                        coords = [[int(round(p[0])), int(round(p[1]))] for p in poly_xy]
                        poly = Polygon(coords).simplify(2.0)
                        coords_s = [[int(round(x)), int(round(y))] for x, y in list(poly.exterior.coords)]
                    except Exception:
                        coords_s = [[int(round(p[0])), int(round(p[1]))] for p in poly_xy]
                    cls_idx = int(box.cls) if hasattr(box, "cls") else 0
                    cls_name = seg_results.names[cls_idx] if seg_results.names else str(cls_idx)
                    rooms.append({
                        "room_id": f"{image_id}_room_{room_counter}",
                        "room_class": cls_name,
                        "polygon": coords_s,
                        "symbols": [],
                        "distances": []
                    })
                    room_counter += 1
    else:
        print("⚠️ WARNING: segmentation returned no masks")

    symbols = []
    symbol_counter = 1

    if getattr(det_results, "boxes", None) is not None:
        det_shape = getattr(det_results, "orig_shape", None)
        if det_shape is None:
            det_shape = (img_h, img_w)
        if isinstance(det_shape, (list, tuple)) and len(det_shape) == 2:
            # keep legacy logic to estimate src shape
            h_d, w_d = det_shape if det_shape[0] > det_shape[1] else (det_shape[1], det_shape[0])
            src_w = None
            max_coord = 0
            for b in det_results.boxes:
                try:
                    coords = b.xyxy[0].tolist()
                except Exception:
                    coords = [float(x) for x in b.xyxy[0]]
                max_coord = max(max_coord, max(coords))
            if max_coord > max(img_w, img_h) + 1:
                src_w = int(max_coord)
                src_h = src_w
            else:
                src_w, src_h = img_w, img_h
        else:
            src_w, src_h = img_w, img_h

        for box in det_results.boxes:
            try:
                x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]
            except Exception:
                x1, y1, x2, y2 = [float(v) for v in box.xyxy[0]]
            bbox_scaled = scale_bbox_to_image([x1, y1, x2, y2], (src_w, src_h), (img_w, img_h))
            cx, cy = bbox_center(bbox_scaled)
            try:
                conf = float(box.conf[0])
            except Exception:
                conf = float(getattr(box, "conf", 1.0))
            cls_idx = int(box.cls) if hasattr(box, "cls") else 0
            cls_name = det_results.names[cls_idx] if det_results.names else str(cls_idx)

            if conf < det_conf_thres:
                continue

            symbols.append({
                "id": f"{image_id}_sym_{symbol_counter}",
                "class": cls_name,
                "bbox": [float(bbox_scaled[0]), float(bbox_scaled[1]), float(bbox_scaled[2]), float(bbox_scaled[3])],
                "center": [float(cx), float(cy)],
                "conf": float(conf)
            })
            symbol_counter += 1
    else:
        print("⚠️ WARNING: detection returned no boxes")

    # assign symbols into rooms using the same helper, but helper expects numeric ids; it's fine since we used string ids above
    rooms, unassigned = assign_symbols_to_rooms(rooms, symbols, image_size)

    for i in range(len(rooms)):
        rooms[i] = compute_distances(rooms[i])

    # Build the Neo4j-friendly summary for this image
    image_summary = {
        "image_id": image_id,
        "file_name": base_name,
        "width": img_w,
        "height": img_h,
        "rooms": rooms,
        "unassigned_symbols": unassigned
    }
    return image_summary

# -------- Folder batch + single JSON output --------

# def process_folder_to_single_json(folder_path, segmentation_model_path, detection_model_path,
#                                   det_conf_thres=0.3, keep_plot=True, save_visuals=True,
#                                   output_json="combined_floorplan_summary.json"):
#     valid_ext = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff"}
#     images = [f for f in os.listdir(folder_path)
#               if os.path.splitext(f.lower())[1] in valid_ext]

#     if not images:
#         print("❌ No valid images found in folder.")
#         return

#     combined_results = {"images": []}
#     print(f"📁 Found {len(images)} images. Starting batch inference...")

#     for idx, img_name in enumerate(images, 1):
#         img_path = os.path.join(folder_path, img_name)
#         forced_img_id = f"img_{idx}"   # ✅ override image_id
#         print(f"\n[{idx}/{len(images)}] Processing → {img_name} as {forced_img_id}")

#         try:
#             # We pass forced_img_id to process_floorplan
#             image_summary = process_floorplan(
#                 image_path=img_path,
#                 segmentation_model_path=segmentation_model_path,
#                 detection_model_path=detection_model_path,
#                 det_conf_thres=det_conf_thres,
#                 keep_plot=keep_plot,
#                 forced_image_id=forced_img_id      # ✅ important new argument
#             )

#             # Ensure the summary has the forced ID
#             image_summary["image_id"] = forced_img_id

#             combined_results["images"].append(image_summary)

#             if save_visuals:
#                 rooms = image_summary["rooms"]
#                 vis_path = os.path.join(folder_path, f"{forced_img_id}_preview.jpg")
#                 try:
#                     visualize_room_assignments(img_path, rooms, vis_path)
#                 except Exception as e:
#                     print("Visualization error:", e)

#         except Exception as e:
#             print(f"   ❌ Error processing {img_name}: {e}")

#     # # Save combined JSON (single file)
#     # output_path = os.path.join(folder_path, output_json)
#     # with open(output_path, "w") as jf:
#     #     json.dump(combined_results, jf, indent=2)

#     # print(f"\n🎉 Batch inference completed!")
#     # print(f"📄 Combined summary saved at: {output_path}")
#     return combined_results

def process_folder_to_single_json(folder_path, segmentation_model_path, detection_model_path,
                                  det_conf_thres=0.3, keep_plot=True, save_visuals=True,
                                  output_json="processed/combined_floorplan_summary.json"):
    valid_ext = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff"}
    images = [f for f in os.listdir(folder_path)
              if os.path.splitext(f.lower())[1] in valid_ext]

    if not images:
        print("❌ No valid images found in folder.")
        return {"images": []}

    combined_results = {"images": []}
    print(f"📁 Found {len(images)} images. Starting batch inference...")

    for idx, img_name in enumerate(images, 1):
        img_path = os.path.join(folder_path, img_name)
        forced_img_id = f"img_{idx}"   # unique ID

        try:
            image_summary = process_floorplan(
                image_path=img_path,
                segmentation_model_path=segmentation_model_path,
                detection_model_path=detection_model_path,
                det_conf_thres=det_conf_thres,
                keep_plot=keep_plot,
                forced_image_id=forced_img_id
            )
            image_summary["image_id"] = forced_img_id
            combined_results["images"].append(image_summary)

            if save_visuals:
                # Save preview visualizations
                vis_path = os.path.join("visuals", f"{forced_img_id}_preview.jpg")
                visualize_room_assignments(img_path, image_summary["rooms"], vis_path)

                

        except Exception as e:
            print(f"❌ Error processing {img_name}: {e}")

    # Save combined JSON to processed folder
    os.makedirs(os.path.dirname(output_json), exist_ok=True)
    with open(output_json, "w") as f:
        json.dump(combined_results, f, indent=2)

    print(f"🎉 Batch inference completed! JSON saved to {output_json}")
    return combined_results


# -------- Example usage --------
# if __name__ == "__main__":
#     # single image example
#     image_path = "2_page-0007_jpg.rf.412c7fb42931ed00a2b77a2f8e8b75b3.jpg"
#     seg_model = "best7_Yolo_IS_model.pt"
#     det_model = "best2.pt"
#     image_folder="images"

#     # To process a single image and get the single-image summary:
#     # single_summary = process_floorplan(image_path, seg_model, det_model, det_conf_thres=0.25)
#     # Save single-image JSON if you want:
#     # with open("floorplan_single_summary.json", "w") as f:
#     #     json.dump({"images": [single_summary]}, f, indent=2)

#     # To process a folder of images and produce a single combined JSON:
#     process_folder_to_single_json(image_folder, seg_model, det_model,
#                                   det_conf_thres=0.25, keep_plot=False, save_visuals=False)
#     print("Done.")
