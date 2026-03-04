import numpy as np
import pandas as pd
import shap
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import io
import base64


class SHAPExplainer:
    def __init__(self, model_bundle: dict):
        self.pipeline = model_bundle['pipeline']
        self.feature_names = model_bundle['feature_names']
        self.clf = self.pipeline.named_steps['clf']
        self.scaler = self.pipeline.named_steps['scaler']
        self.explainer = shap.TreeExplainer(self.clf)

    def explain(self, input_data: dict) -> dict:
        df = pd.DataFrame([input_data], columns=self.feature_names)
        X_scaled = self.scaler.transform(df)
        X_scaled_df = pd.DataFrame(X_scaled, columns=self.feature_names)

        raw = self.explainer(X_scaled_df)

        try:
            vals = raw.values
            if vals.ndim == 3:
                sv = vals[0, :, 1].astype(float)
            elif vals.ndim == 2:
                sv = vals[0, :].astype(float)
            else:
                sv = vals.astype(float)

            ev = raw.base_values
            if hasattr(ev, '__len__'):
                if ev.ndim == 2:
                    base_value = float(ev[0, 1])
                else:
                    base_value = float(ev[0])
            else:
                base_value = float(ev)

        except Exception:
            legacy = self.explainer.shap_values(X_scaled_df)
            if isinstance(legacy, list):
                sv = np.array(legacy[1][0], dtype=float)
                ev = self.explainer.expected_value
                base_value = float(ev[1]) if hasattr(ev, '__len__') else float(ev)
            else:
                sv = np.array(legacy[0], dtype=float)
                ev = self.explainer.expected_value
                base_value = float(ev[1]) if hasattr(ev, '__len__') else float(ev)

        feature_importance = {
            k: round(float(v), 6)
            for k, v in zip(self.feature_names, sv)
        }
        chart_b64 = self._plot_waterfall(sv, base_value)

        return {
            'feature_importance': feature_importance,
            'shap_values': [float(x) for x in sv],
            'base_value': base_value,
            'chart_b64': chart_b64
        }

    def _plot_waterfall(self, shap_vals: np.ndarray, base_val: float) -> str:
        fig, ax = plt.subplots(figsize=(9, 5))
        fig.patch.set_facecolor('#0f1117')
        ax.set_facecolor('#0f1117')

        colors = ['#ef4444' if float(v) < 0 else '#22c55e' for v in shap_vals]
        bars = ax.barh(self.feature_names, shap_vals.tolist(),
                       color=colors, edgecolor='none', height=0.55)

        for bar, val in zip(bars, shap_vals.tolist()):
            ax.text(
                val + (0.003 if val >= 0 else -0.003),
                bar.get_y() + bar.get_height() / 2,
                f'{val:+.4f}',
                va='center',
                ha='left' if val >= 0 else 'right',
                fontsize=9,
                color='#e2e8f0',
                fontweight='bold'
            )

        ax.axvline(0, color='#94a3b8', linewidth=0.8, linestyle='--')
        ax.set_xlabel('SHAP Value (impact on model output)', color='#94a3b8', fontsize=10)
        ax.set_title('Feature Contribution to Prediction', color='#f1f5f9',
                     fontsize=13, fontweight='bold', pad=12)
        ax.tick_params(colors='#94a3b8', labelsize=9)
        for spine in ax.spines.values():
            spine.set_edgecolor('#334155')

        plt.tight_layout()
        buf = io.BytesIO()
        plt.savefig(buf, format='png', dpi=130, bbox_inches='tight',
                    facecolor=fig.get_facecolor())
        plt.close(fig)
        buf.seek(0)
        return base64.b64encode(buf.read()).decode('utf-8')