from flask import Flask, jsonify, request, render_template
from pathlib import Path
import joblib
import pandas as pd

from auth import auth
from database import init_db, get_db_connection


# =====================================
# PROJECT DIRECTORY
# =====================================

BASE_DIR = Path(__file__).resolve().parent.parent

MODEL_PATH = BASE_DIR / "models" / "heart_model.pkl"

TEMPLATE_PATH = BASE_DIR / "frontend" / "templates"
STATIC_PATH = BASE_DIR / "frontend" / "static"


# =====================================
# FLASK APPLICATION
# =====================================

app = Flask(
    __name__,
    template_folder=str(TEMPLATE_PATH),
    static_folder=str(STATIC_PATH)
)

# Register Authentication APIs
app.register_blueprint(auth)

# Initialize Database
init_db()


# =====================================
# LOAD TRAINED ML MODEL
# =====================================

model_package = joblib.load(MODEL_PATH)

model = model_package["model"]
threshold = model_package["threshold"]
features = model_package["features"]


# =====================================
# HOME / LOGIN PAGE
# =====================================

@app.route("/")
def home():
    return render_template("login.html")


# =====================================
# REGISTER PAGE
# =====================================

@app.route("/register")
def register_page():
    return render_template("register.html")


# =====================================
# DASHBOARD PAGE
# =====================================

@app.route("/dashboard")
def dashboard():
    return render_template("dashboard.html")


# =====================================
# PREDICTION PAGE
# =====================================

@app.route("/predict-page")
def prediction_page():
    return render_template("prediction.html")


# =====================================
# PREDICTION HISTORY PAGE
# =====================================

@app.route("/history-page")
def history_page():
    return render_template("history.html")


# =====================================
# MODEL PERFORMANCE PAGE
# =====================================

@app.route("/performance")
def performance_page():
    return render_template("performance.html")


# =====================================
# HEALTH CHECK API
# =====================================

@app.route("/health")
def health():

    return jsonify({
        "status": "OK",
        "model_loaded": True
    })


# =====================================
# HEART DISEASE PREDICTION API
# =====================================

@app.route("/predict", methods=["POST"])
def predict():

    try:

        data = request.get_json()

        if not data:
            return jsonify({
                "error": "Please provide patient details."
            }), 400

        # Check required features
        missing_features = [
            feature for feature in features
            if feature not in data
        ]

        if missing_features:
            return jsonify({
                "error": "Missing required features",
                "missing_features": missing_features
            }), 400

        # Arrange input according to model feature order
        input_data = {
            feature: data[feature]
            for feature in features
        }

        input_df = pd.DataFrame([input_data])

        # Model prediction probability
        probability = float(
            model.predict_proba(input_df)[0][1]
        )

        # Apply threshold
        prediction = int(probability >= threshold)

        # Generate prediction result
        if prediction == 1:

            result = "Higher predicted likelihood of cardiovascular disease"

        else:

            result = "Lower predicted likelihood of cardiovascular disease"

        # =====================================
        # SAVE PREDICTION HISTORY
        # =====================================

        user_id = data.get("user_id")
        history_saved = False

        if user_id is not None:

            conn = get_db_connection()

            try:

                cursor = conn.cursor()

                cursor.execute(
                    """
                    INSERT INTO predictions
                    (user_id, result, probability)
                    VALUES (?, ?, ?)
                    """,
                    (
                        user_id,
                        result,
                        probability * 100
                    )
                )

                conn.commit()
                history_saved = True

            finally:

                conn.close()

        # =====================================
        # API RESPONSE
        # =====================================

        return jsonify({

            "prediction": prediction,

            "result": result,

            "probability": round(
                probability * 100, 2
            ),

            "threshold": threshold,

            "history_saved": history_saved,

            "message": "This is an experimental ML prediction, not a medical diagnosis."

        }), 200

    except (ValueError, TypeError) as error:

        return jsonify({
            "error": "Invalid input values",
            "details": str(error)
        }), 400

    except Exception as error:

        return jsonify({
            "error": "Prediction failed",
            "details": str(error)
        }), 500


# =====================================
# PREDICTION HISTORY API
# =====================================

@app.route("/history/<int:user_id>", methods=["GET"])
def prediction_history(user_id):

    conn = None

    try:

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT id, result, probability, created_at
            FROM predictions
            WHERE user_id = ?
            ORDER BY created_at DESC
            """,
            (user_id,)
        )

        records = cursor.fetchall()

        history = []

        for record in records:

            history.append({

                "id": record["id"],

                "result": record["result"],

                "probability": record["probability"],

                "created_at": record["created_at"]

            })

        return jsonify({

            "user_id": user_id,

            "total_predictions": len(history),

            "history": history

        }), 200

    except Exception as error:

        return jsonify({
            "error": "Unable to fetch prediction history",
            "details": str(error)
        }), 500

    finally:

        if conn is not None:
            conn.close()


# =====================================
# RUN FLASK SERVER
# =====================================

if __name__ == "__main__":

    app.run(debug=True)