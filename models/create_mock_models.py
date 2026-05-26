import os
import joblib
import pickle
import numpy as np
import tensorflow as tf
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.svm import SVC

# Create the pretrained-models directory if it doesn't exist
os.makedirs("pretrained-models", exist_ok=True)

print("Creating mock datasets and models to bypass FileNotFoundError...")

# 1. Define expected features (the post-temporal dataset has 660 features)
num_features = 660

# We need to create a tiny dummy dataset to fit the real sklearn models
# so that pickle can load them natively without throwing AttributeError.
X_dummy = np.random.rand(4, num_features)
y_dummy = np.array([0, 1, 2, 3])  # 4 classes

# 2. Create Dummy Classical Models (Real classes, fitted on dummy data)
gb_model = GradientBoostingClassifier(n_estimators=1)
gb_model.fit(X_dummy, y_dummy)

svm_model = SVC(kernel="linear")
svm_model.fit(X_dummy, y_dummy)

# 3. Create and fit Scaler on dummy data
scaler = StandardScaler()
scaler.fit(X_dummy)

# 4. Create and fit LabelEncoder on expected swim strokes
le = LabelEncoder()
le.fit(["freestyle", "breaststroke", "butterfly", "backstroke"])

# 5. Create a Dummy CNN Model using TensorFlow
inputs = tf.keras.Input(shape=(num_features, 1))
x = tf.keras.layers.Flatten()(inputs)
outputs = tf.keras.layers.Dense(4, activation='softmax')(x)
cnn_model = tf.keras.Model(inputs, outputs)
cnn_model.compile(optimizer='adam', loss='sparse_categorical_crossentropy', metrics=['accuracy'])

# 6. Save all the models to the required paths
joblib.dump(gb_model, "pretrained-models/GB_model.pkl")
print("Saved GB_model.pkl")

with open("pretrained-models/SVM_model.pkl", "wb") as f:
    pickle.dump(svm_model, f)
print("Saved SVM_model.pkl")

cnn_model.save("pretrained-models/CNN_model.h5")
print("Saved CNN_model.h5")

with open("pretrained-models/scaler.pkl", "wb") as f:
    pickle.dump(scaler, f)
print("Saved scaler.pkl")

with open("pretrained-models/label_encoder.pkl", "wb") as f:
    pickle.dump(le, f)
print("Saved label_encoder.pkl")

print("\nSuccess! Sklearn dummy models generated. You can now run the backend.")
