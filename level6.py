import os
import sys
import importlib
import traceback
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from PIL import Image, ImageTk

# --- SYSTEM SETUP ---
# Ensure the script can find the level modules (level1.py, level2.py, etc.) in the current directory
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

class LZWLevel6App:
    def __init__(self, root):
        """Initialize the main Graphical User Interface (GUI) and window settings."""
        self.root = root
        self.root.title("LZW Compression Engine - Multi-Level Suite")
        self.root.geometry("1000x750")
        self.root.configure(bg="#f5f6f7") # Set a modern light background
        
        self.filename = None
        self._build_ui()

    def _build_ui(self):
        """Constructs the visual layout using Tkinter frames and widgets."""
        
        # --- TOP CONTROL BAR: File selection and algorithm choice ---
        header_frame = tk.LabelFrame(self.root, text=" 📂 File & Method Selection ", font=("Arial", 10, "bold"), padx=10, pady=10)
        header_frame.pack(side=tk.TOP, fill=tk.X, padx=15, pady=10)
        
        tk.Button(header_frame, text="Select Source File", command=self.load_file, 
                  bg="#3498db", fg="white", font=("Arial", 9, "bold"), padx=10).pack(side=tk.LEFT, padx=10)
        
        # Method Selector: Radio buttons to switch between L1 and L5
        method_container = tk.Frame(header_frame)
        method_container.pack(side=tk.LEFT, padx=20)
        
        self.method_var = tk.StringVar(value="Level 1")
        methods = [
            ("Text (L1)", "Level 1"), ("Gray (L2)", "Level 2"), 
            ("Gray Diff (L3)", "Level 3"), ("Color (L4)", "Level 4"), 
            ("Color Diff (L5)", "Level 5")
        ]
        for text, val in methods:
            tk.Radiobutton(method_container, text=text, variable=self.method_var, value=val, 
                           font=("Arial", 9)).pack(side=tk.LEFT, padx=5)

        # --- ACTION PANEL: Buttons for main operations ---
        action_frame = tk.Frame(self.root, pady=5)
        action_frame.pack(side=tk.TOP, fill=tk.X, padx=15)
        
        self.comp_btn = tk.Button(action_frame, text="⬇ COMPRESS", command=self.compress, 
                                  bg="#2ecc71", fg="white", font=("Arial", 11, "bold"), width=15)
        self.comp_btn.pack(side=tk.LEFT, padx=10)
        
        self.decomp_btn = tk.Button(action_frame, text="⬆ DECOMPRESS", command=self.decompress, 
                                    bg="#e67e22", fg="white", font=("Arial", 11, "bold"), width=15)
        self.decomp_btn.pack(side=tk.LEFT, padx=10)

        # --- STATISTICS BOX: Real-time calculation results ---
        self.info_box = tk.LabelFrame(self.root, text=" 📊 Compression Statistics ", font=("Arial", 10, "bold"), padx=15, pady=10)
        self.info_box.pack(side=tk.TOP, fill=tk.X, padx=15, pady=10)
        
        self.info_label = tk.Label(self.info_box, text="Waiting for operation...", 
                                   justify=tk.LEFT, font=("Consolas", 10), fg="#2c3e50")
        self.info_label.pack(side=tk.LEFT)

        # --- PREVIEW AREA: Side-by-side view of original vs decompressed ---
        preview_container = tk.Frame(self.root)
        preview_container.pack(side=tk.BOTTOM, fill=tk.BOTH, expand=True, padx=15, pady=10)
        
        # Left Panel for Original
        self.left_box = tk.LabelFrame(preview_container, text=" Original Preview ", labelanchor="n")
        self.left_box.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5)
        self.original_canvas = tk.Label(self.left_box, bg="#dfe4ea")
        self.original_canvas.pack(expand=True, fill=tk.BOTH, padx=5, pady=5)
        
        # Right Panel for Decompressed Result
        self.right_box = tk.LabelFrame(preview_container, text=" Decompressed Result ", labelanchor="n")
        self.right_box.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=5)
        self.decompressed_canvas = tk.Label(self.right_box, bg="#dfe4ea")
        self.decompressed_canvas.pack(expand=True, fill=tk.BOTH, padx=5, pady=5)

    def get_coder_class(self, method):
        """DYNAMIC LOADING: This is the 'brain' that loads level1.py, level2.py, etc. at runtime."""
        try:
            mapping = {
                "Level 1": ("level1", "LZWCoding"),
                "Level 2": ("level2", "LZWCoding"),
                "Level 3": ("level3", "Level3LZW"),
                "Level 4": ("level4", "Level4LZW"),
                "Level 5": ("level5", "Level5LZW")
            }
            module_name, class_name = mapping[method]
            # Load the file as a module dynamically
            module = importlib.import_module(module_name)
            importlib.reload(module) # Ensure we have the latest code
            return getattr(module, class_name) # Return the class itself
        except Exception as e:
            messagebox.showerror("Module Error", f"Could not find {method} implementation.")
            return None

    def load_file(self):
        """Handles opening the file and generating the first preview."""
        self.filename = filedialog.askopenfilename()
        if not self.filename: return
        
        file_ext = os.path.basename(self.filename)
        self.left_box.config(text=f" Original: {file_ext} ")
        
        # If it's an image, show a thumbnail
        if self.filename.lower().endswith(('.png', '.bmp', '.jpg', '.jpeg')):
            try:
                img = Image.open(self.filename)
                img.thumbnail((400, 400))
                img_tk = ImageTk.PhotoImage(img)
                self.original_canvas.configure(image=img_tk)
                self.original_canvas.image = img_tk
            except:
                self.original_canvas.configure(text="Preview not available")
        else:
            self.original_canvas.configure(image='', text=f"Document Loaded")

    def compress(self):
        """Orchestrates the compression process based on the selected Level."""
        if not self.filename:
            messagebox.showwarning("Warning", "Select a file first!")
            return
            
        method = self.method_var.get()
        CoderClass = self.get_coder_class(method)
        if not CoderClass: return
        
        try:
            # Level 1 & 2 use slightly different function signatures
            if method in ["Level 1", "Level 2"]:
                dtype = 'text' if method == "Level 1" else 'image'
                coder = CoderClass(self.filename, dtype)
                func = coder.compress_text_file if method == "Level 1" else coder.compress_image_file
                out_path, ent, avg, cr, raw_size, comp_size = func()
            else:
                # Levels 3, 4, and 5 use the standardized .compress() method
                coder = CoderClass(self.filename)
                out_path, ent, avg, cr, raw_size, comp_size = coder.compress()
                
            # Update UI with stats
            self.info_label.configure(text=f"Entropy: {ent:.4f} | Avg Code: {avg:.2f} bits | Ratio: {cr:.2f}x\n"
                                           f"Input: {raw_size} bytes | Compressed: {comp_size} bytes", fg="#27ae60")
            messagebox.showinfo("Success", f"Compressed: {os.path.basename(out_path)}")
        except Exception:
            messagebox.showerror("Error", traceback.format_exc())

    def decompress(self):
        """Orchestrates decompression and displays the reconstructed result."""
        if not self.filename: return
        method = self.method_var.get()
        CoderClass = self.get_coder_class(method)
        if not CoderClass: return
        
        # Logic to locate the appropriate .bin file based on the original filename
        comp_file = self.filename
        if not comp_file.endswith('.bin'):
            suffix_map = {"Level 1": "_compressed.bin", "Level 2": "_compressed.bin", 
                          "Level 3": "_level3_compressed.bin", "Level 4": "_level4_compressed.bin", 
                          "Level 5": "_level5_compressed.bin"}
            comp_file += suffix_map.get(method, "")

        if not os.path.exists(comp_file):
            messagebox.showerror("Error", "Compressed binary file not found.")
            return

        try:
            if method == "Level 1":
                coder = CoderClass(comp_file, 'text')
                out_path = coder.decompress_text_file(comp_file)
                self.decompressed_canvas.configure(image='', text=f"Text Result Saved")
            elif method == "Level 2":
                coder = CoderClass(comp_file, 'image')
                out_path = coder.decompress_image_file(comp_file)
                self._show_result(out_path)
            else:
                coder = CoderClass(comp_file)
                out_path = coder.decompress(comp_file)
                self._show_result(out_path)
            messagebox.showinfo("Success", "Decompression Complete!")
        except Exception:
            messagebox.showerror("Error", traceback.format_exc())

    def _show_result(self, path):
        """Displays the resulting image after decompression in the right-hand panel."""
        img = Image.open(path)
        img.thumbnail((400, 400))
        img_tk = ImageTk.PhotoImage(img)
        self.decompressed_canvas.configure(image=img_tk)
        self.decompressed_canvas.image = img_tk

if __name__ == "__main__":
    root = tk.Tk()
    app = LZWLevel6App(root)
    root.mainloop()