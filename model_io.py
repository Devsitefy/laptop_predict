"""Loader for the reviewed, bundled scikit-learn artifact (not arbitrary uploads)."""
import hashlib
from pathlib import Path
import pickle

from joblib.numpy_pickle import NumpyUnpickler
from sklearn.pipeline import Pipeline

ROOT = Path(__file__).resolve().parent
MODEL_PATH = ROOT / "laptop_price_model.pkl"
MODEL_SHA256 = "5669791b46a8258b1fed5bd77ec25386655693e4ead55e119cb13a7d078312de"
EXPECTED_GLOBALS = {
    ("joblib.numpy_pickle", "NumpyArrayWrapper"),
    ("numpy", "dtype"), ("numpy", "ndarray"), ("numpy", "float64"),
    ("numpy._core.multiarray", "_reconstruct"), ("numpy._core.multiarray", "scalar"),
    ("numpy.core.multiarray", "_reconstruct"), ("numpy.core.multiarray", "scalar"),
    ("sklearn.pipeline", "Pipeline"),
    ("sklearn.compose._column_transformer", "ColumnTransformer"),
    ("sklearn.impute._base", "SimpleImputer"),
    ("sklearn.preprocessing._encoders", "OneHotEncoder"),
    ("sklearn.ensemble._forest", "RandomForestRegressor"),
    ("sklearn.tree._classes", "DecisionTreeRegressor"),
    ("sklearn.tree._tree", "Tree"),
    ("sklearn.preprocessing._function_transformer", "FunctionTransformer"),
    ("sklearn.utils._bunch", "Bunch"),
    ("builtins", "slice"),
}

class BundledModelUnpickler(NumpyUnpickler):
    def find_class(self, module, name):
        if (module, name) not in EXPECTED_GLOBALS:
            raise pickle.UnpicklingError(f"Неожиданный тип в модели: {module}.{name}")
        return super().find_class(module, name)

def load_model(path=MODEL_PATH):
    """Check the exact supplied file before deserializing. No external model uploads."""
    path = Path(path)
    with path.open("rb") as fh:
        if hashlib.file_digest(fh, "sha256").hexdigest() != MODEL_SHA256:
            raise ValueError("Файл модели отличается от версии, проверенной для этого проекта.")
        fh.seek(0)
        model = BundledModelUnpickler(str(path), fh, ensure_native_byte_order=True).load()
    if not isinstance(model, Pipeline) or list(model.named_steps) != ["preprocess", "model"]:
        raise ValueError("Неожиданная структура модели: нужен Pipeline с предобработкой.")
    return model
