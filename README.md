# LZW Multi-Level Compression Suite (COMP204 Project)

This project implements a multi-stage data compression suite based on the **LZW (Lempel-Ziv-Welch)** algorithm. It covers everything from basic text compression to advanced differential RGB image processing across 5 distinct levels, managed by a centralized Graphical User Interface (GUI).

## 🚀 Project Architecture (Levels)

| Level | Function | Data Type | Key Feature |
| :--- | :--- | :--- | :--- |
| **Level 1** | Standard LZW | Text (.txt) | ASCII-based dictionary growth & CSV logging for analysis. |
| **Level 2** | Grayscale LZW | Image (Gray) | Direct LZW mapping of 8-bit pixel intensities (0-255). |
| **Level 3** | Differential Gray | Image (Gray) | **DPCM Pre-processing**: Compresses pixel differences to reduce entropy. |
| **Level 4** | Standard RGB | Image (Color) | Concatenates R, G, and B channels into a single stream for LZW. |
| **Level 5** | Differential RGB | Image (Color) | **Maximum Efficiency**: Uses differential encoding on all 3 color channels. |
| **Level 6** | Integrated GUI | Interface | Tkinter-based dashboard to manage all compression methods. |

## 🛠️ Installation & Usage

### Prerequisites
Ensure you have Python 3.x installed along with the following libraries:
```bash
pip install Pillow numpy