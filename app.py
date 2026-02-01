from flask import Flask, render_template, request, jsonify, send_from_directory
import os
import json
from werkzeug.utils import secure_filename
import sys
import cv2
import numpy as np

# Add current directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import your existing modules
from inference_multi_image import process_floorplan,process_folder_to_single_json
from batch_aura_chatbot import ask_question, db
from batch_aura_push import push_combined_summary_to_neo4j
    


app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['PROCESSED_FOLDER'] = 'processed'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
app.config['VISUALS_FOLDER']='visuals'

# Create necessary folders
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['PROCESSED_FOLDER'], exist_ok=True)

# Model paths - update these to your actual paths
SEGMENTATION_MODEL = "best7_Yolo_IS_model.pt"
DETECTION_MODEL = "best2.pt"

# Visualization mode: 'clean', 'legend', or 'minimal'
# 'clean' = shapes only, no labels or legend
# 'legend' = shapes with small legend showing color coding
# 'minimal' = single color scheme, no labels
VISUALIZATION_MODE = 'clean'  # Change this to switch modes

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'bmp', 'tif', 'tiff'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def generate_clean_visualizations(image_path, result, image_id,save_dir=None):
    """
    Generate clean visualization images without class names and confidence scores
    """
    # Read the original image
    img = cv2.imread(image_path)
    if img is None:
        raise ValueError(f"Cannot read image: {image_path}")
    
    # Create copies for segmented and detected views
    seg_img = img.copy()
    det_img = img.copy()
    
    # Generate random colors for rooms
    np.random.seed(42)  # For consistent colors
    room_colors = {}
    
    # Draw room segmentation (polygons only, no labels)
    for room in result.get('rooms', []):
        if not room.get('polygon'):
            continue
        
        # Generate or get color for this room
        if room['room_id'] not in room_colors:
            room_colors[room['room_id']] = tuple([int(x) for x in np.random.randint(0, 256, size=3)])
        
        color = room_colors[room['room_id']]
        polygon = np.array(room['polygon'], np.int32)
        
        # Draw filled polygon with transparency
        overlay = seg_img.copy()
        cv2.fillPoly(overlay, [polygon], color)
        cv2.addWeighted(overlay, 0.3, seg_img, 0.7, 0, seg_img)
        
        # Draw polygon outline
        cv2.polylines(seg_img, [polygon], isClosed=True, color=color, thickness=3)
    
    # Draw symbol detection (bounding boxes only, no labels)
    for room in result.get('rooms', []):
        color = room_colors.get(room['room_id'], (0, 255, 0))
        
        for symbol in room.get('symbols', []):
            bbox = symbol.get('bbox', [])
            if len(bbox) == 4:
                x1, y1, x2, y2 = map(int, bbox)
                # Draw bounding box only
                cv2.rectangle(det_img, (x1, y1), (x2, y2), color, 2)
    
    # Draw unassigned symbols
    for symbol in result.get('unassigned_symbols', []):
        bbox = symbol.get('bbox', [])
        if len(bbox) == 4:
            x1, y1, x2, y2 = map(int, bbox)
            # Draw in red for unassigned
            cv2.rectangle(det_img, (x1, y1), (x2, y2), (0, 0, 255), 2)
    
    if save_dir:
        os.makedirs(save_dir, exist_ok=True)
        seg_path = os.path.join(save_dir, f"{image_id}_segmented.jpg")
        det_path = os.path.join(save_dir, f"{image_id}_detected.jpg")
    else:
        seg_path = f"{image_id}_segmented.jpg"
        det_path = f"{image_id}_detected.jpg"
    
    cv2.imwrite(seg_path, seg_img)
    cv2.imwrite(det_path, det_img)
    
    print(f"Clean visualizations saved: {seg_path}, {det_path}")
    return seg_path, det_path

@app.route('/')
def index():
    """Main page"""
    return render_template('index.html')

# @app.route('/api/upload', methods=['POST'])
# def upload_file():
#     """Handle floorplan image upload and processing"""
#     if 'file' not in request.files:
#         return jsonify({'error': 'No file provided'}), 400
    
#     file = request.files['file']
#     if file.filename == '':
#         return jsonify({'error': 'No file selected'}), 400
    
#     if not allowed_file(file.filename):
#         return jsonify({'error': 'Invalid file type. Allowed: PNG, JPG, JPEG, BMP, TIF, TIFF'}), 400
    
#     try:
#         # Save uploaded file
#         filename = secure_filename(file.filename)
#         filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
#         file.save(filepath)
        
#         image_id = f"img_{filename.rsplit('.', 1)[0]}"
        
#         print(f"\n{'='*70}")
#         print(f"📤 PROCESSING: {filename}")
#         print(f"{'='*70}")
        
#         # STEP 1: Process with YOLO (keep_plot=False to prevent labeled images)
#         print(f"🔍 Running YOLO models...")
#         result = process_floorplan(
#             image_path=filepath,
#             segmentation_model_path=SEGMENTATION_MODEL,
#             detection_model_path=DETECTION_MODEL,
#             det_conf_thres=0.25,
#             keep_plot=False,  # ⚠️ MUST be False - prevents YOLO from creating labeled images
#             forced_image_id=image_id
#         )
        
#         print(f"✅ YOLO complete:")
#         print(f"   Rooms: {len(result['rooms'])}")
#         print(f"   Symbols: {sum(len(r.get('symbols', [])) for r in result['rooms'])}")
        
#         # STEP 2: Generate our clean visualizations
#         print(f"🎨 Creating clean visualizations...")
#         seg_path, det_path = generate_clean_visualizations(filepath, result, image_id)
        
#         if not os.path.exists(seg_path) or not os.path.exists(det_path):
#             raise Exception("Failed to create visualization images")
        
#         print(f"✅ Clean images saved:")
#         print(f"   {seg_path}")
#         print(f"   {det_path}")
        
#         # STEP 3: Save JSON with all metadata (labels, confidence, etc.)
#         result_json_path = os.path.join(app.config['PROCESSED_FOLDER'], f'{image_id}_result.json')
#         with open(result_json_path, 'w') as f:
#             json.dump(result, f, indent=2)
#         print(f"✅ JSON saved: {result_json_path}")
        
#         print(f"{'='*70}\n")
        
#         return jsonify({
#             'success': True,
#             'image_id': image_id,
#             'segmented_image': f"{image_id}_segmented.jpg",
#             'detected_image': f"{image_id}_detected.jpg",
#             'stats': {
#                 'total_rooms': len(result['rooms']),
#                 'total_symbols': sum(len(r.get('symbols', [])) for r in result['rooms']),
#                 'unassigned_symbols': len(result.get('unassigned_symbols', []))
#             }
#         })
    
#     except Exception as e:
#         print(f"\n❌ ERROR: {str(e)}")
#         import traceback
#         traceback.print_exc()
#         return jsonify({'error': str(e)}), 500

@app.before_request
def reset_on_page_load():
    """Reset everything on fresh page load."""
    if request.endpoint == 'index':
        reset_folders()

def reset_folders():
    """Clear uploads, visuals, and processed (except JSON)"""
    folders = [app.config['UPLOAD_FOLDER'], 'visuals']
    for folder in folders:
        if os.path.exists(folder):
            for f in os.listdir(folder):
                path = os.path.join(folder, f)
                if os.path.isfile(path):
                    os.remove(path)
        else:
            os.makedirs(folder, exist_ok=True)
    # Optional: clear Neo4j database
    # try:
    #     db.clear_database()
    #     print("✅ Neo4j database cleared")
    # except Exception as e:
    #     print("⚠️ Neo4j clear failed:", e)
# first batch working
# @app.route('/api/upload', methods=['POST'])
# def upload_files():
#     """Handle multiple floorplan uploads and processing"""
#     files = request.files.getlist('files[]')  # ⚠️ matches frontend's FormData key
#     if not files or len(files) == 0:
#         return jsonify({'error': 'No files provided'}), 400

#     images_data = []

#     for file in files:
#         if file.filename == '':
#             continue
#         if not allowed_file(file.filename):
#             continue

#         try:
#             filename = secure_filename(file.filename)
#             filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
#             file.save(filepath)

#             image_id = f"img_{filename.rsplit('.', 1)[0]}"

#             # STEP 1: Process with YOLO
#             result = process_floorplan(
#                 image_path=filepath,
#                 segmentation_model_path=SEGMENTATION_MODEL,
#                 detection_model_path=DETECTION_MODEL,
#                 det_conf_thres=0.25,
#                 keep_plot=False,
#                 forced_image_id=image_id
#             )

#             # STEP 2: Generate clean visualizations
#             seg_path, det_path = generate_clean_visualizations(filepath, result, image_id)

#             # STEP 3: Save JSON metadata
#             result_json_path = os.path.join(app.config['PROCESSED_FOLDER'], f'{image_id}_result.json')
#             with open(result_json_path, 'w') as f:
#                 json.dump(result, f, indent=2)

#             images_data.append({
#                 'image_id': image_id,
#                 'segmented_image': f"{image_id}_segmented.jpg",
#                 'detected_image': f"{image_id}_detected.jpg",
#                 'stats': {
#                     'total_rooms': len(result['rooms']),
#                     'total_symbols': sum(len(r.get('symbols', [])) for r in result['rooms']),
#                     'unassigned_symbols': len(result.get('unassigned_symbols', []))
#                 }
#             })

#         except Exception as e:
#             print(f"❌ ERROR processing {file.filename}: {e}")
#             import traceback
#             traceback.print_exc()
#             continue

#     if len(images_data) == 0:
#         return jsonify({'error': 'No valid images processed'}), 400

#     return jsonify({
#         'success': True,
#         'images': images_data
#     })

@app.route('/api/upload', methods=['POST'])
def upload_files():
    """Handle multiple floorplan uploads and generate visuals + combined summary"""
    reset_folders()
    if 'file' not in request.files:
        return jsonify({'error': 'No files provided'}), 400

    files = request.files.getlist('file')  # ⚠️ get all uploaded files
    if not files:
        return jsonify({'error': 'No files selected'}), 400

    processed_images = []
    try:
        image_idx=1
        for file in files:
            if file.filename == '':
                continue
            if not allowed_file(file.filename):
                continue

            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)

            image_id = f"img_{image_idx}"

            # STEP 1: process floorplan (same as before)
            result = process_floorplan(
                image_path=filepath,
                segmentation_model_path=SEGMENTATION_MODEL,
                detection_model_path=DETECTION_MODEL,
                det_conf_thres=0.25,
                keep_plot=False,
                forced_image_id=image_id
            )

            # STEP 2: generate clean visuals
            seg_path, det_path = generate_clean_visualizations(filepath, result, image_id,save_dir=app.config['VISUALS_FOLDER'])

            processed_images.append({
                'image_id': image_id,
                'segmented_image': f"{image_id}_segmented.jpg",
                'detected_image': f"{image_id}_detected.jpg",
                'stats': {
                    'total_rooms': len(result['rooms']),
                    'total_symbols': sum(len(r.get('symbols', [])) for r in result['rooms']),
                    'unassigned_symbols': len(result.get('unassigned_symbols', []))
                }
            })
            image_idx+=1

        # STEP 3: generate combined summary JSON
        combined_summary = process_folder_to_single_json(app.config['UPLOAD_FOLDER'],segmentation_model_path=SEGMENTATION_MODEL,
                detection_model_path=DETECTION_MODEL,)
        summary_path = os.path.join(app.config['PROCESSED_FOLDER'], 'combined_summary.json')
        with open(summary_path, 'w') as f:
            json.dump(combined_summary, f, indent=2)
        #Push new data to aura    
        try:
            print("Pushing New data to aura")
            combined_json_path = os.path.join(
            app.config["PROCESSED_FOLDER"],
            "combined_floorplan_summary.json"
            )
            push_combined_summary_to_neo4j(
            json_path=combined_json_path,
            clean_existing=True   # set False if you want incremental
            )
            print("Done pushing data")
        except Exception as e:
            return jsonify({
                "success": False,
                "error": str(e)
            }), 500
        return jsonify({'success': True, 'images': processed_images})

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

def process_floorplan_folder(filepaths):
    """Process multiple images into single JSON using inference_multi_image."""
    temp_folder = app.config['UPLOAD_FOLDER']
    # process_folder_to_single_json expects folder path
    combined_results =process_folder_to_single_json(
        folder_path=temp_folder,
        segmentation_model_path=SEGMENTATION_MODEL,
        detection_model_path=DETECTION_MODEL,
        det_conf_thres=0.25,
        keep_plot=False,
        save_visuals=False,
        output_json="combined_floorplan_summary.json"
    )
    return combined_results

@app.route('/api/chat', methods=['POST'])
def chat():
    """Handle chatbot queries"""
    data = request.get_json()
    question = data.get('question', '').strip()
    
    if not question:
        return jsonify({'error': 'No question provided'}), 400
    
    try:
        answer = ask_question(question)
        return jsonify({
            'success': True,
            'answer': answer
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e),
            'answer': 'Sorry, I encountered an error processing your question. Please try rephrasing it.'
        })

@app.route('/api/stats', methods=['GET'])
def get_stats():
    """Get database statistics"""
    try:
        schema_info = db.get_schema_info()
        return jsonify({
            'success': True,
            'stats': schema_info
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# @app.route('/images/<path:filename>')
# def serve_image(filename):
#     """Serve processed images"""
#     # Check in current directory first (for _segmented and _detected images)
#     if os.path.exists(filename):
#         return send_from_directory('.', filename)
#     # Check in processed folder
#     return send_from_directory(app.config['PROCESSED_FOLDER'], filename)
@app.route('/images/<path:filename>')
def serve_image(filename):
    """Serve visualization images"""
    return send_from_directory(app.config['VISUALS_FOLDER'], filename)

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)