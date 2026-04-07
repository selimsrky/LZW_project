import os
import math
from PIL import Image
import numpy as np

class Level4LZW:
    def __init__(self, filename):
        """Initialize Level 4 for Standard RGB processing. 
        Dictionary starts at 256 for standard 8-bit color values."""
        self.filename = filename
        self.codelength = None
        self.dict_size_initial = 256

    def calculate_entropy(self, data):
        """Calculates Shannon Entropy for the RGB pixel stream. 
        Evaluates the uncertainty/information density of the combined color data."""
        counts = {}
        for symbol in data:
            counts[symbol] = counts.get(symbol, 0) + 1
        entropy = 0
        total = len(data)
        for count in counts.values():
            p = count / total
            entropy -= p * math.log2(p)
        return entropy

    def encode_image(self, data_list):
        """Core LZW Encoding: Detects repeating color patterns across the pixel stream."""
        dict_size = self.dict_size_initial
        # Dictionary stores tuples representing sequences of color values
        dictionary = {tuple([i]): i for i in range(dict_size)}
        w = []
        result = []
        for k in data_list:
            wk = w + [k]
            if tuple(wk) in dictionary:
                w = wk
            else:
                result.append(dictionary[tuple(w)])
                dictionary[tuple(wk)] = dict_size # Expand dictionary with new color pattern
                dict_size += 1
                w = [k]
        if w:
            result.append(dictionary[tuple(w)])
        
        # Determine bit-width needed for the binary representation of the largest index
        self.codelength = math.ceil(math.log2(dict_size)) if dict_size > 1 else 1
        return result

    def decode_image(self, encoded_values):
        """Core LZW Decoding: Reconstructs the color pixel stream using the index codes."""
        dict_size = self.dict_size_initial
        dictionary = {i: [i] for i in range(dict_size)}
        result = []
        
        if not encoded_values:
            return result
            
        w = dictionary[encoded_values.pop(0)]
        result.extend(w)
        for k in encoded_values:
            if k in dictionary:
                entry = dictionary[k]
            elif k == dict_size:
                # Handle special ScWSc pattern where the code is not yet in dictionary
                entry = w + [w[0]]
            else:
                raise ValueError('Bad compressed k: %s' % k)
            result.extend(entry)
            dictionary[dict_size] = w + [entry[0]]
            dict_size += 1
            w = entry
        return result

    def compress(self):
        """Workflow: RGB Image -> 1D Flattened Stream -> LZW Encoding -> Binary Output."""
        # Open image and ensure it is in 3-channel RGB mode
        img = Image.open(self.filename).convert('RGB')
        arr = np.array(img)
        shape = arr.shape # Original dimensions (Height, Width, Channels)
        # Flatten the 3D RGB matrix (H, W, 3) into a long 1D list of values
        flat_data = arr.flatten().tolist()
        
        entropy = self.calculate_entropy(flat_data)
        encoded_ints = self.encode_image(flat_data)
        encoded_bits = self.int_list_to_binary_string(encoded_ints)
        
        # Meta-header: Store Height, Width, and Channel count (e.g., "512,512,3|")
        shape_info = f"{shape[0]},{shape[1]},{shape[2]}|"
        shape_bits = ''.join(format(ord(i), '08b') for i in shape_info)
        
        # Assemble bitstream: Metadata + BitLength Info + Compressed Data
        full_bits = shape_bits + self.add_code_length_info(encoded_bits)
        padded_bits = self.pad_encoded_data(full_bits)
        byte_array = self.get_byte_array(padded_bits)

        output_path = self.filename + '_level4_compressed.bin'
        with open(output_path, 'wb') as out_file:
            out_file.write(bytes(byte_array))

        # Metrics for efficiency analysis
        uncompressed_size = os.path.getsize(self.filename)
        compressed_size = len(byte_array)
        compression_ratio = uncompressed_size / compressed_size if compressed_size != 0 else 0
        avg_code_length = (compressed_size * 8) / len(encoded_ints) if len(encoded_ints) != 0 else 0

        return output_path, entropy, avg_code_length, compression_ratio, uncompressed_size, compressed_size

    def decompress(self, input_path):
        """Workflow: Binary File -> Bitstream Extraction -> LZW Decoding -> 3D Image Reshaping."""
        with open(input_path, 'rb') as in_file:
            compressed_data = in_file.read()

        # Reconstruct the string of bits
        bit_string = ''.join(bin(byte)[2:].rjust(8, '0') for byte in compressed_data)
        bit_string = self.remove_padding(bit_string)
        
        # Parse shape metadata from the binary header
        shape_info = ""
        while True:
            char_bits = bit_string[:8]
            bit_string = bit_string[8:]
            char = chr(int(char_bits, 2))
            if char == '|':
                break
            shape_info += char
            
        parts = shape_info.split(',')
        h, w, c = int(parts[0]), int(parts[1]), int(parts[2])
        
        # Extract dynamic bit-length and decode integers back to color values
        bit_string = self.extract_code_length_info(bit_string)
        encoded_ints = self.binary_string_to_int_list(bit_string)
        
        decoded_flat = self.decode_image(encoded_ints)
        # Reshape the 1D list back into the original 3D RGB array
        arr = np.array(decoded_flat, dtype=np.uint8).reshape((h, w, c))
        img = Image.fromarray(arr, 'RGB')
            
        output_path = input_path.replace('_level4_compressed.bin', '_level4_decompressed.png')
        img.save(output_path)
        return output_path

    # --- Low-Level Bit and Byte Management ---

    def int_list_to_binary_string(self, int_list):
        """Converts integer codes into a continuous bitstream string."""
        bits = []
        for num in int_list:
            for n in range(self.codelength):
                if num & (1 << (self.codelength - 1 - n)):
                    bits.append('1')
                else:
                    bits.append('0')
        return ''.join(bits)

    def add_code_length_info(self, bitstring):
        """Prepend 8-bit header indicating the codelength used."""
        codelength_info = '{0:08b}'.format(self.codelength)
        return codelength_info + bitstring

    def pad_encoded_data(self, encoded_data):
        """Align bitstream to 8-bit byte boundaries and store padding info."""
        if len(encoded_data) % 8 != 0:
            extra_bits = 8 - len(encoded_data) % 8
            encoded_data += '0' * extra_bits
        else:
            extra_bits = 0
        padding_info = '{0:08b}'.format(extra_bits)
        return padding_info + encoded_data

    def get_byte_array(self, padded_encoded_data):
        """Pack bitstring into a writeable bytearray object."""
        b = bytearray()
        for i in range(0, len(padded_encoded_data), 8):
            byte = padded_encoded_data[i : i + 8]
            b.append(int(byte, 2))
        return b

    def remove_padding(self, padded_encoded_data):
        """Extract padding metadata and trim the extra bits."""
        padding_info = padded_encoded_data[:8]
        encoded_data = padded_encoded_data[8:]
        extra_padding = int(padding_info, 2) 
        if extra_padding != 0:
            encoded_data = encoded_data[:-1 * extra_padding]
        return encoded_data

    def extract_code_length_info(self, bitstring):
        """Read the header to determine the bit-width of LZW codes."""
        codelength_info = bitstring[:8]
        self.codelength = int(codelength_info, 2)
        return bitstring[8:]

    def binary_string_to_int_list(self, bitstring):
        """Split bitstream into fixed-size codes and convert to decimal integers."""
        int_codes = []
        for bits in range(0, len(bitstring), self.codelength):
            int_code = int(bitstring[bits: bits + self.codelength], 2)
            int_codes.append(int_code)
        return int_codes