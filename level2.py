import os
import math
import tkinter as tk
from tkinter import filedialog, messagebox
from PIL import Image, ImageTk
import numpy as np
from io import StringIO

class LZWCoding:
    def __init__(self, filename, data_type="image"):
        """Initialize with the image filename and set the initial dictionary size for 8-bit grayscale (256)."""
        self.filename = filename
        self.data_type = data_type
        self.codelength = None # To be determined by the final dictionary size
        self.dict_size_initial = 256 # 0-255 grayscale values
        self.image_shape = None # Stores (width, height) to reconstruct the image later

    def calculate_entropy(self, data):
        """Calculates Shannon Entropy to evaluate the complexity of the pixel distribution."""
        counts = {}
        for symbol in data:
            counts[symbol] = counts.get(symbol, 0) + 1
        entropy = 0
        total = len(data)
        for count in counts.values():
            p = count / total
            entropy -= p * math.log2(p)
        return entropy

    def compress_image_file(self):
        """Handles the end-to-end compression of a grayscale image."""
        # Convert image to Grayscale ('L' mode) to work with single pixel values (0-255)
        img = Image.open(self.filename).convert('L')
        self.image_shape = img.size # Store (width, height)
        # Flatten the 2D image matrix into a 1D list for LZW processing
        arr = np.array(img).flatten().tolist()
        
        entropy = self.calculate_entropy(arr)
        # Step 1: LZW encoding (Patterns of pixels -> Integer codes)
        encoded_ints = self.encode_image(arr)
        # Step 2: Convert integer list to a raw bitstream
        encoded_bits = self.int_list_to_binary_string(encoded_ints)
        
        # Step 3: Create shape metadata (e.g., "512,512|") so the decompressor knows the dimensions
        shape_info = f"{self.image_shape[1]},{self.image_shape[0]}|"
        shape_bits = ''.join(format(ord(i), '08b') for i in shape_info)
        
        # Combine metadata (Shape + CodeLength) with the actual compressed pixel data
        full_bits = shape_bits + self.add_code_length_info(encoded_bits)
        # Add padding to make the bitstream divisible by 8 (byte-aligned)
        padded_bits = self.pad_encoded_data(full_bits)
        # Convert bitstring to actual bytes
        byte_array = self.get_byte_array(padded_bits)

        output_path = self.filename + '_compressed.bin'
        with open(output_path, 'wb') as out_file:
            out_file.write(bytes(byte_array))

        # Metrics for the UI
        uncompressed_size = os.path.getsize(self.filename)
        compressed_size = len(byte_array)
        compression_ratio = uncompressed_size / compressed_size if compressed_size != 0 else 0
        avg_code_length = (compressed_size * 8) / len(encoded_ints) if len(encoded_ints) != 0 else 0

        return output_path, entropy, avg_code_length, compression_ratio, uncompressed_size, compressed_size

    def decompress_image_file(self, input_path):
        """Reverses the compression process to reconstruct the original grayscale image."""
        with open(input_path, 'rb') as in_file:
            compressed_data = in_file.read()

        # Convert bytes back to a bitstring
        bit_string = ''.join(bin(byte)[2:].rjust(8, '0') for byte in compressed_data)
        bit_string = self.remove_padding(bit_string)
        
        # Extract Shape Metadata by reading bits until the '|' delimiter is found
        shape_info = ""
        while True:
            char_bits = bit_string[:8]
            bit_string = bit_string[8:]
            char = chr(int(char_bits, 2))
            if char == '|':
                break
            shape_info += char
            
        parts = shape_info.split(',')
        h, w = int(parts[0]), int(parts[1])
        
        # Extract LZW code length and convert bits back to integer codes
        bit_string = self.extract_code_length_info(bit_string)
        encoded_ints = self.binary_string_to_int_list(bit_string)
        
        # Perform LZW decoding to get back the flattened pixel list
        decoded_flat = self.decode_image(encoded_ints)
        # Reshape the 1D list back into the original 2D image matrix (H x W)
        arr = np.array(decoded_flat, dtype=np.uint8).reshape((h, w))
        img = Image.fromarray(arr, 'L')
            
        output_path = input_path.replace('_compressed.bin', '_decompressed.png')
        img.save(output_path)
        return output_path

    def encode_image(self, data_list):
        """Core LZW Encoder optimized for pixel sequences (tuples)."""
        dict_size = self.dict_size_initial
        # Dictionary uses tuples of pixels as keys
        dictionary = {tuple([i]): i for i in range(dict_size)}
        w = [] # Current pixel sequence
        result = []
        for k in data_list:
            wk = w + [k]
            if tuple(wk) in dictionary:
                w = wk
            else:
                result.append(dictionary[tuple(w)])
                dictionary[tuple(wk)] = dict_size # Add new pixel pattern to dict
                dict_size += 1
                w = [k]
        if w:
            result.append(dictionary[tuple(w)])
        
        # Calculate dynamic bits per code based on the final dictionary size
        self.codelength = math.ceil(math.log2(dict_size)) if dict_size > 1 else 1
        return result

    def decode_image(self, encoded_values):
        """Core LZW Decoder that reconstructs the pixel pattern dictionary."""
        dict_size = self.dict_size_initial
        dictionary = {i: [i] for i in range(dict_size)}
        result = []
        
        if not encoded_values:
            return result
            
        # First code is always in the initial dictionary
        w = dictionary[encoded_values.pop(0)]
        result.extend(w)
        for k in encoded_values:
            if k in dictionary:
                entry = dictionary[k]
            elif k == dict_size:
                # Special case for LZW: pattern not yet in dictionary
                entry = w + [w[0]]
            else:
                raise ValueError('Bad compressed k: %s' % k)
            result.extend(entry)
            # Add reconstructed pattern back into the dictionary
            dictionary[dict_size] = w + [entry[0]]
            dict_size += 1
            w = entry
        return result

    # --- Utility Methods for Bitstream Manipulation ---

    def int_list_to_binary_string(self, int_list):
        """Converts integer codes to a fixed-length bitstring."""
        bits = []
        for num in int_list:
            for n in range(self.codelength):
                if num & (1 << (self.codelength - 1 - n)):
                    bits.append('1')
                else:
                    bits.append('0')
        return ''.join(bits)

    def add_code_length_info(self, bitstring):
        """Prepends the LZW codelength (8 bits) as a header."""
        codelength_info = '{0:08b}'.format(self.codelength)
        return codelength_info + bitstring

    def pad_encoded_data(self, encoded_data):
        """Ensures the bitstring length is a multiple of 8, adding padding info to the header."""
        if len(encoded_data) % 8 != 0:
            extra_bits = 8 - len(encoded_data) % 8
            encoded_data += '0' * extra_bits
        else:
            extra_bits = 0
        padding_info = '{0:08b}'.format(extra_bits)
        return padding_info + encoded_data

    def get_byte_array(self, padded_encoded_data):
        """Converts bitstring groups of 8 into actual byte values."""
        b = bytearray()
        for i in range(0, len(padded_encoded_data), 8):
            byte = padded_encoded_data[i : i + 8]
            b.append(int(byte, 2))
        return b

    def remove_padding(self, padded_encoded_data):
        """Reads padding header and trims the trailing bits."""
        padding_info = padded_encoded_data[:8]
        encoded_data = padded_encoded_data[8:]
        extra_padding = int(padding_info, 2) 
        if extra_padding != 0:
            encoded_data = encoded_data[:-1 * extra_padding]
        return encoded_data

    def extract_code_length_info(self, bitstring):
        """Reads the codelength header to correctly slice the bitstream."""
        codelength_info = bitstring[:8]
        self.codelength = int(codelength_info, 2)
        return bitstring[8:]

    def binary_string_to_int_list(self, bitstring):
        """Slices the bitstream into fixed-size chunks and converts them back to integers."""
        int_codes = []
        for bits in range(0, len(bitstring), self.codelength):
            int_code = int(bitstring[bits: bits + self.codelength], 2)
            int_codes.append(int_code)
        return int_codes