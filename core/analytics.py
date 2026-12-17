"""Matplotlib visualization engine for route occupancy and revenue analytics.

Implements the extension requirement:
- Plot the occupancy of each route with Matplotlib
- Suggest an extra bus whenever occupancy exceeds 90%
"""

from __future__ import annotations

import io
from pathlib import Path
from typing import Optional

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

from core.manager import TransitManager
from core.models import EXTRA_BUS_THRESHOLD


class OccupancyPlotter:
    """Generates styled dark-mode Matplotlib PNG charts for web & CLI."""

    BG_COLOR = "#0B1120"
    CARD_COLOR = "#111827"
    GRID_COLOR = "#1F2937"
    TEXT_PRIMARY = "#F8FAFC"
    TEXT_MUTED = "#94A3B8"
    EMERALD = "#10B981"
    AMBER = "#F59E0B"
    CRIMSON = "#F43F5E"
    CYAN = "#06B6D4"
    INDIGO = "#6366F1"

    def __init__(self, manager: TransitManager) -> None:
        self.manager = manager

    def render_occupancy_chart(
        self,
        trip_date: Optional[str] = None,
        save_path: Optional[Path | str] = None,
    ) -> bytes:
        """Render route occupancy bar chart with 90% threshold and extra-bus callouts."""
        effective_date = None if trip_date in (None, "", "ALL") else trip_date
        data = self.manager.get_route_peak_occupancy(effective_date)
        labels = [f"{row['route_number']}\n({row['booked']}/{row['capacity']})" for row in data]
        values = [float(row["occupancy_pct"]) for row in data]
        colors = [
            self.CRIMSON if v > EXTRA_BUS_THRESHOLD else (self.AMBER if v >= 70.0 else self.EMERALD)
            for v in values
        ]

        fig, ax = plt.subplots(figsize=(10.5, 5.2), dpi=150)
        fig.patch.set_facecolor(self.BG_COLOR)
        ax.set_facecolor(self.CARD_COLOR)

        x_positions = list(range(len(labels)))
        bars = ax.bar(
            x_positions,
            values,
            width=0.56,
            color=colors,
            edgecolor="#FFFFFF22",
            linewidth=1.1,
            zorder=3,
        )

        # 90% Extra-Bus Threshold Line
        ax.axhline(
            y=EXTRA_BUS_THRESHOLD,
            color=self.CRIMSON,
            linestyle="--",
            linewidth=1.8,
            alpha=0.9,
            zorder=4,
        )
        ax.text(
            len(labels) - 0.55 if labels else 0,
            EXTRA_BUS_THRESHOLD + 2.2,
            "90% Extra-Bus Threshold",
            color="#FDA4AF",
            fontsize=9.5,
            fontweight="bold",
            ha="right",
            zorder=5,
        )

        # Value labels + EXTRA BUS badge for routes > 90%
        for bar, pct in zip(bars, values):
            cx = bar.get_x() + bar.get_width() / 2.0
            ax.text(
                cx,
                pct + 2.0,
                f"{pct:.1f}%",
                ha="center",
                va="bottom",
                color=self.TEXT_PRIMARY,
                fontsize=10,
                fontweight="bold",
                zorder=5,
            )
            if pct > EXTRA_BUS_THRESHOLD:
                ax.text(
                    cx,
                    min(pct + 9.5, 114.0),
                    "EXTRA BUS!",
                    ha="center",
                    va="bottom",
                    color="#FFF1F2",
                    fontsize=8.2,
                    fontweight="bold",
                    bbox=dict(
                        boxstyle="round,pad=0.28",
                        facecolor=self.CRIMSON,
                        edgecolor="#FDA4AF",
                        linewidth=0.9,
                    ),
                    zorder=6,
                )

        ax.set_xticks(x_positions)
        ax.set_xticklabels(labels, color=self.TEXT_PRIMARY, fontsize=9.5, fontweight="bold")
        ax.set_ylim(0, 126)
        ax.set_ylabel("Seat Occupancy (%)", color=self.TEXT_MUTED, fontsize=10.5, fontweight="bold")
        subtitle = (
            f"Trip Date: {effective_date}"
            if effective_date
            else "Peak Occupancy Across All Active Trips"
        )
        if effective_date and all(v == 0.0 for v in values):
            ax.text(
                (len(labels) - 1) / 2.0 if labels else 0.5,
                52,
                f"No seat bookings recorded for {effective_date}.\nSelect an active trip date or click 'Reset Demo to Today'.",
                ha="center",
                va="center",
                color=self.TEXT_MUTED,
                fontsize=10.5,
                bbox=dict(
                    boxstyle="round,pad=0.6",
                    facecolor=self.BG_COLOR,
                    edgecolor="#334155",
                ),
                zorder=6,
            )
        ax.set_title(
            f"Campus Bus Route Occupancy & Extra-Bus Demand Monitor\n{subtitle}",
            color=self.TEXT_PRIMARY,
            fontsize=13,
            fontweight="bold",
            pad=32,
        )

        ax.grid(axis="y", color=self.GRID_COLOR, linestyle="-", linewidth=0.9, zorder=0)
        ax.tick_params(axis="y", colors=self.TEXT_MUTED, labelsize=9.5)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        for spine in ("left", "bottom"):
            ax.spines[spine].set_color("#334155")

        legend_handles = [
            Patch(facecolor=self.EMERALD, label="Normal (< 70%)"),
            Patch(facecolor=self.AMBER, label="High Demand (70% - 90%)"),
            Patch(facecolor=self.CRIMSON, label="Critical (> 90% -> Extra Bus)"),
        ]
        ax.legend(
            handles=legend_handles,
            loc="lower center",
            bbox_to_anchor=(0.5, 1.01),
            ncol=3,
            frameon=True,
            facecolor=self.BG_COLOR,
            edgecolor="#334155",
            labelcolor=self.TEXT_PRIMARY,
            fontsize=8.8,
        )

        plt.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png", facecolor=fig.get_facecolor(), dpi=150)
        plt.close(fig)

        png_bytes = buf.getvalue()
        if save_path is not None:
            Path(save_path).write_bytes(png_bytes)
        return png_bytes

    def render_revenue_chart(
        self,
        month: Optional[str] = None,
        save_path: Optional[Path | str] = None,
    ) -> bytes:
        """Render monthly pass revenue & concession savings per route."""
        summary = self.manager.get_monthly_revenue_summary(month)
        by_route = summary["by_route"]

        fig, ax = plt.subplots(figsize=(10.5, 4.8), dpi=150)
        fig.patch.set_facecolor(self.BG_COLOR)
        ax.set_facecolor(self.CARD_COLOR)

        if not by_route:
            ax.text(
                0.5,
                0.5,
                "No bus passes issued yet for this period.",
                color=self.TEXT_MUTED,
                ha="center",
                va="center",
                fontsize=12,
            )
            ax.axis("off")
        else:
            routes = [str(item["route_number"]) for item in by_route]
            revenues = [float(item["revenue"]) for item in by_route]
            savings = [float(item["concession_savings"]) for item in by_route]

            y_pos = list(range(len(routes)))
            bars = ax.barh(
                y_pos,
                revenues,
                height=0.52,
                color=self.CYAN,
                alpha=0.92,
                label="Net Pass Revenue (Rs)",
                zorder=3,
            )
            ax.barh(
                y_pos,
                savings,
                left=revenues,
                height=0.52,
                color=self.INDIGO,
                alpha=0.85,
                label="<=5km Concession Granted (Rs)",
                zorder=3,
            )

            max_val = max((r + s for r, s in zip(revenues, savings)), default=1000.0)
            for bar, rev, sav, item in zip(bars, revenues, savings, by_route):
                cy = bar.get_y() + bar.get_height() / 2.0
                ax.text(
                    rev + sav + max_val * 0.02,
                    cy,
                    f"Rs {rev:,.0f} ({item['passes_issued']} passes)",
                    va="center",
                    ha="left",
                    color=self.TEXT_PRIMARY,
                    fontsize=9.2,
                    fontweight="bold",
                    zorder=5,
                )

            ax.set_yticks(y_pos)
            ax.set_yticklabels(routes, color=self.TEXT_PRIMARY, fontsize=10, fontweight="bold")
            ax.invert_yaxis()
            ax.set_xlim(0, max_val * 1.32)
            ax.set_xlabel("Amount (INR / Rs)", color=self.TEXT_MUTED, fontsize=10, fontweight="bold")
            period_label = month if month else "All Months"
            ax.set_title(
                f"Monthly Bus Pass Revenue & Concession Breakdown ({period_label})",
                color=self.TEXT_PRIMARY,
                fontsize=12.5,
                fontweight="bold",
                pad=14,
            )
            ax.grid(axis="x", color=self.GRID_COLOR, linestyle="-", linewidth=0.9, zorder=0)
            ax.tick_params(axis="x", colors=self.TEXT_MUTED, labelsize=9.5)
            for spine in ("top", "right"):
                ax.spines[spine].set_visible(False)
            for spine in ("left", "bottom"):
                ax.spines[spine].set_color("#334155")
            ax.legend(
                loc="lower right",
                frameon=True,
                facecolor=self.BG_COLOR,
                edgecolor="#334155",
                labelcolor=self.TEXT_PRIMARY,
                fontsize=9,
            )

        plt.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png", facecolor=fig.get_facecolor(), dpi=150)
        plt.close(fig)

        png_bytes = buf.getvalue()
        if save_path is not None:
            Path(save_path).write_bytes(png_bytes)
        return png_bytes
