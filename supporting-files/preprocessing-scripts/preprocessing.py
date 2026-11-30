import os
import random
from PIL import Image

# --- Configuration ---
# Define the base directory for the project.
BASE_DIR = 'main'

# Define the source and destination paths.
RAW_TRAIN_DIR = os.path.join(BASE_DIR, 'raw', 'train')
PROCESSED_TRAIN_DIR = os.path.join(BASE_DIR, 'processed', 'train')

RAW_IMAGES_DIR = os.path.join(RAW_TRAIN_DIR, 'images')
RAW_LABELS_DIR = os.path.join(RAW_TRAIN_DIR, 'labels')

PROCESSED_IMAGES_DIR = os.path.join(PROCESSED_TRAIN_DIR, 'images')
PROCESSED_LABELS_DIR = os.path.join(PROCESSED_TRAIN_DIR, 'labels')

# --- Helper Functions ---

def create_directories():
    """Create the necessary processed directories if they don't exist."""
    print("Creating destination directories...")
    os.makedirs(PROCESSED_IMAGES_DIR, exist_ok=True)
    os.makedirs(PROCESSED_LABELS_DIR, exist_ok=True)
    print("Directories created.")

def process_data():
    """
    Randomly flips half of the training data and saves it to the processed folder.
    Copies the other half directly.
    """
    if not os.path.exists(RAW_IMAGES_DIR):
        print(f"Error: The source directory {RAW_IMAGES_DIR} does not exist.")
        return

    # Get a list of all image filenames
    image_files = [f for f in os.listdir(RAW_IMAGES_DIR) if f.endswith(('.jpg', '.png', '.jpeg'))]

    if not image_files:
        print("No image files found in the source directory.")
        return

    # Randomly select half of the images to be flipped.
    num_images_to_flip = len(image_files) // 2
    images_to_flip = random.sample(image_files, num_images_to_flip)

    print(f"Total images found: {len(image_files)}")
    print(f"Flipping {len(images_to_flip)} images.")

    # Process each image
    for filename in image_files:
        image_path = os.path.join(RAW_IMAGES_DIR, filename)
        label_path = os.path.join(RAW_LABELS_DIR, f"{os.path.splitext(filename)[0]}.txt")

        if filename in images_to_flip:
            # Print the name of the image being flipped
            print(f"Flipping image: {filename}")
            # This image will be flipped
            try:
                # 1. Flip the image
                with Image.open(image_path) as img:
                    width, height = img.size
                    flipped_img = img.transpose(Image.FLIP_LEFT_RIGHT)
                    flipped_filename = f"flipped_{filename}"
                    flipped_img_path = os.path.join(PROCESSED_IMAGES_DIR, flipped_filename)
                    flipped_img.save(flipped_img_path)
                
                # 2. Flip the keypoints
                if os.path.exists(label_path):
                    with open(label_path, 'r') as f:
                        lines = f.readlines()
                    
                    flipped_labels = []
                    for line in lines:
                        # Assuming the format is 'x y'
                        try:
                            x_old, y_old = map(float, line.strip().split())
                            # Calculate the new x-coordinate for the flipped image
                            x_new = width - x_old
                            flipped_labels.append(f"{x_new} {y_old}\n")
                        except ValueError:
                            # Handle potential malformed lines
                            print(f"Warning: Skipping malformed line in {label_path}: {line}")
                            continue

                    flipped_label_filename = f"flipped_{os.path.splitext(filename)[0]}.txt"
                    flipped_label_path = os.path.join(PROCESSED_LABELS_DIR, flipped_label_filename)
                    with open(flipped_label_path, 'w') as f:
                        f.writelines(flipped_labels)
                else:
                    print(f"Warning: Label file not found for {filename}. Skipping keypoint flip.")
            
            except Exception as e:
                print(f"An error occurred while processing {filename}: {e}")

        else:
            # This image will be copied as is
            # 1. Copy the original image
            original_img_path = os.path.join(PROCESSED_IMAGES_DIR, filename)
            with open(image_path, 'rb') as src, open(original_img_path, 'wb') as dst:
                dst.write(src.read())

            # 2. Copy the original keypoints
            if os.path.exists(label_path):
                original_label_path = os.path.join(PROCESSED_LABELS_DIR, f"{os.path.splitext(filename)[0]}.txt")
                with open(label_path, 'r') as src, open(original_label_path, 'w') as dst:
                    dst.write(src.read())
            else:
                print(f"Warning: Label file not found for {filename}. Skipping keypoint copy.")
                
    print("Data processing complete.")

if __name__ == "__main__":
    create_directories()
    process_data()