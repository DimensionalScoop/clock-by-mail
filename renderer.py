"""SVG rendering for Blades in the Dark clocks."""

import colorsys
import math
from typing import List, Optional

try:
    import cairosvg

    HAS_CAIRO = True
except ImportError:
    HAS_CAIRO = False

from models import Clock


class ClockRenderer:
    """Handles SVG generation for clocks."""

    CLOCK_SIZE = 120
    CLOCK_SPACING = 140
    ROW_HEIGHT = 160
    MARGIN = 20

    def _get_clock_color(self, clock_index: int, total_clocks: int) -> str:
        """Generate a muted color for a clock based on its index."""
        if total_clocks == 1:
            hue = 0.6  # Blue for single clock
        else:
            # Ensure we don't divide by zero and spread colors across full spectrum
            hue = (clock_index / total_clocks) % 1.0

        # Muted colors: moderate saturation, good lightness
        saturation = 0.6
        lightness = 0.5

        rgb = colorsys.hls_to_rgb(hue, lightness, saturation)
        rgb_int = tuple(int(c * 255) for c in rgb)
        return f"#{rgb_int[0]:02x}{rgb_int[1]:02x}{rgb_int[2]:02x}"

    def generate_svg(self, clocks: List[Clock]) -> Optional[str]:
        """Generate SVG representation of all clocks."""
        if not clocks:
            return None

        persistent = [c for c in clocks if c.persist]
        regular = [c for c in clocks if not c.persist]

        groups = [g for g in [persistent, regular] if g]
        max_per_row = max(len(group) for group in groups) if groups else 0

        width = max_per_row * self.CLOCK_SPACING + 2 * self.MARGIN
        height = len(groups) * self.ROW_HEIGHT + 2 * self.MARGIN

        svg_parts = [
            f'<svg width="{width}" height="{height}" xmlns="http://www.w3.org/2000/svg">',
            "<style>text { font-family: Arial, sans-serif; font-size: 12px; text-anchor: middle; }</style>",
        ]

        for row, group in enumerate(groups):
            for col, clock in enumerate(group):
                x = self.MARGIN + col * self.CLOCK_SPACING + self.CLOCK_SIZE // 2
                y = self.MARGIN + row * self.ROW_HEIGHT + self.CLOCK_SIZE // 2
                # Calculate global clock index for consistent colors
                global_index = sum(len(g) for g in groups[:row]) + col
                svg_parts.append(
                    self._render_clock(clock, x, y, global_index, len(clocks))
                )

        svg_parts.append("</svg>")
        return "".join(svg_parts)

    def _render_clock(
        self,
        clock: Clock,
        center_x: int,
        center_y: int,
        clock_index: int,
        total_clocks: int,
    ) -> str:
        """Render a single clock as SVG elements."""
        radius = self.CLOCK_SIZE // 2
        parts = []
        color = self._get_clock_color(clock_index, total_clocks)

        # Outer circle
        parts.append(
            f'<circle cx="{center_x}" cy="{center_y}" r="{radius}" '
            'fill="none" stroke="#333" stroke-width="2"/>'
        )

        # Segments
        if clock.size > 0:
            segment_angle = 360 / clock.size
            for i in range(clock.size):
                start_angle = i * segment_angle - 90  # Start from top
                end_angle = start_angle + segment_angle
                filled = i < clock.progress

                parts.append(
                    self._create_segment(
                        center_x,
                        center_y,
                        radius,
                        start_angle,
                        end_angle,
                        filled,
                        color,
                    )
                )

        # Clock name
        text_y = center_y + radius + 15
        parts.append(f'<text x="{center_x}" y="{text_y}">{clock.name}</text>')

        # Progress indicator
        progress_text = f"{clock.progress}/{clock.size}"
        progress_y = text_y + 15
        parts.append(
            f'<text x="{center_x}" y="{progress_y}" fill="#666">{progress_text}</text>'
        )

        return "".join(parts)

    def _create_segment(
        self,
        cx: int,
        cy: int,
        radius: int,
        start_angle: float,
        end_angle: float,
        filled: bool,
        color: str,
    ) -> str:
        """Create SVG path for a clock segment."""
        # Convert to radians
        start_rad = math.radians(start_angle)
        end_rad = math.radians(end_angle)

        # Calculate points
        x1 = cx + radius * math.cos(start_rad)
        y1 = cy + radius * math.sin(start_rad)
        x2 = cx + radius * math.cos(end_rad)
        y2 = cy + radius * math.sin(end_rad)

        # Large arc flag for segments > 180 degrees
        large_arc = "1" if end_angle - start_angle > 180 else "0"

        fill_color = color if filled else "none"
        stroke_color = "#333"

        path = (
            f'<path d="M {cx} {cy} L {x1} {y1} '
            f'A {radius} {radius} 0 {large_arc} 1 {x2} {y2} Z" '
            f'fill="{fill_color}" stroke="{stroke_color}" stroke-width="1"/>'
        )

        return path

    def svg_to_png(self, svg_content: str) -> bytes:
        """Convert SVG to PNG bytes."""
        if not HAS_CAIRO:
            raise ImportError("cairosvg is required for PNG conversion")
        return cairosvg.svg2png(bytestring=svg_content.encode("utf-8"))

    def save_svg_to_file(self, svg_content: str, filename: str) -> None:
        """Save SVG content to file."""
        with open(filename, "w") as f:
            f.write(svg_content)

    def save_png_to_file(self, svg_content: str, filename: str) -> None:
        """Save SVG as PNG file."""
        png_data = self.svg_to_png(svg_content)
        with open(filename, "wb") as f:
            f.write(png_data)
