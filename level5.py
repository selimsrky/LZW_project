import os
import math
from PIL import Image
import numpy as np

class Level5LZW:
    def __init__(self, filename):
        """Initialize Level 5: Differential RGB.
        Dictionary size is 512 to accommodate differential range (-255 to +255)."""
        self.filename = filename
        self.codelength = None
        self.dict_size_initial = 512

    def calculate_entropy(self, data):
        """Calculates Shannon Entropy for the differential RGB stream.
        Expect lower values compared to Level 4 due to differential pre-processing."""
        counts = {}
        for symbol in data:
            counts[symbol] = counts.get(symbol, 0) + 1
        entropy = 0
        total = len(data)
        for count in counts.values():
            p = count / total
            entropy -= p * math.log2(p)
        return entropy

    def get_diff_array(self, arr):
        """PRE-PROCESSING: Calculates pixel differences for a single color channel.
        Reduces spatial redundancy by focusing on pixel-to-pixel changes."""
        N, M = arr.shape
        darr = np.zeros((N, M), dtype=np.int32)
        darr[0, 0] = arr[0, 0] # Anchor pixel
        
        # Calculate vertical differences for the first column
        for i in range(1, N):
            darr[i, 0] = int(arr[i, 0]) - int(arr[i-1, 0])
        
        # Calculate horizontal differences for all subsequent pixels
        for i in range(N):
            for j in range(1, M):
                darr[i, j] = int(arr[i, j]) - int(arr[i, j-1])
        
        # Shift values by +255 to ensure positive keys for the LZW dictionary
        return darr.flatten() + 255

    def reconstruct_diff_array(self, flat_diff, shape):
        """POST-PROCESSING: Reverses the differential encoding to recover the original color channel."""
        N, M = shape
        darr = (np.array(flat_diff) - 255).reshape((N, M))
        arr = np.zeros((N, M), dtype=np.int32)
        
        arr[0, 0] = darr[0, 0]
        # Re-accumulate vertical references
        for i in range(1, N):
            arr[i, 0] = darr[i, 0] + arr[i-1, 0]
        
        # Re-accumulate horizontal sequences
        for i in range(N):
            for j in range(1, M):
                arr[i, j] = darr[i, j] + arr[i, j-1]
        
        return np.clip(arr, 0, 255).astype(np.uint8)

    def encode_image(self, data_list):
        """Core LZW Encoder: Efficiently compresses the concatenated differential RGB streams."""
        dict_size = self.dict_size_initial
        dictionary = {tuple([i]): i for i in range(dict_size)}
        w = []
        result = []
        for k in data_list:
            wk = w + [k]
            if tuple(wk) in dictionary:
                w = wk
            else:
                result.append(dictionary[tuple(w)])
                dictionary[tuple(wk)] = dict_size
                dict_size += 1
                w = [k]
        if w:
            result.append(dictionary[tuple(w)])
        
        self.codelength = math.ceil(math.log2(dict_size)) if dict_size > 1 else 1
        return result

    def decode_image(self, encoded_values):
        """Core LZW Decoder: Reconstructs the original differential sequence from codes."""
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
                entry = w + [w[0]]
            else:
                raise ValueError('Bad compressed sequence')
            result.extend(entry)
            dictionary[dict_size] = w + [entry[0]]
            dict_size += 1
            w = entry
        return result

    def compress(self):
        """Workflow: RGB Image -> Split Channels -> Differential Encoding -> Concatenation -> LZW."""
        img = Image.open(self.filename).convert('RGB')
        arr = np.array(img)
        shape = arr.shape
        
        # Step 1: Process each color channel (R, G, B) with differential encoding
        diff_flat = []
        for c in range(3):
            diff_flat.extend(self.get_diff_array(arr[:, :, c]).tolist())
        
        # Step 2: Measure information density and encode
        entropy = self.calculate_entropy(diff_flat)
        encoded_ints = self.encode_image(diff_flat)
        encoded_bits = self.int_list_to_binary_string(encoded_ints)
        
        # Step 3: Embed 3D shape metadata (H, W, Channels)
        shape_info = f"{shape[0]},{shape[1]},{shape[2]}|"
        shape_bits = ''.join(format(ord(i), '08b') for i in shape_info)
        
        # Step 4: Finalize bitstream with metadata and dynamic codelength
        full_bits = shape_bits + self.add_code_length_info(encoded_bits)
        padded_bits = self.pad_encoded_data(full_bits)
        byte_array = self.get_byte_array(padded_bits)

        output_path = self.filename + '_level5_compressed.bin'
        with open(output_path, 'wb') as out_file:
            out_file.write(bytes(byte_array))

        # Perform metrics for final comparison
        uncompressed_size = os.path.getsize(self.filename)
        compressed_size = len(byte_array)
        compression_ratio = uncompressed_size / compressed_size if compressed_size != 0 else 0
        avg_code_length = (compressed_size * 8) / len(encoded_ints) if len(encoded_ints) != 0 else 0

        return output_path, entropy, avg_code_length, compression_ratio, uncompressed_size, compressed_size

    def decompress(self, input_path):
        """Workflow: Binary File -> Bitstream -> LZW Decode -> Channel Split -> Reconstruct -> Stack RGB."""
        with open(input_path, 'rb') as in_file:
            compressed_data = in_file.read()

        bit_string = ''.join(bin(byte)[2:].rjust(8, '0') for byte in compressed_data)
        bit_string = self.remove_padding(bit_string)
        
        # Header Parsing: Extract image dimensions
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
        
        # LZW Decoding
        bit_string = self.extract_code_length_info(bit_string)
        encoded_ints = self.binary_string_to_int_list(bit_string)
        decoded_flat = self.decode_image(encoded_ints)
        
        # Post-Processing: Reconstruct each channel individually
        channel_size = h * w
        r = self.reconstruct_diff_array(decoded_flat[:channel_size], (h, w))
        g = self.reconstruct_diff_array(decoded_flat[channel_size:2*channel_size], (h, w))
        b = self.reconstruct_diff_array(decoded_flat[2*channel_size:], (h, w))
        
        # Re-stack channels to form the original color image
        arr = np.stack((r, g, b), axis=-1)
        img = Image.fromarray(arr, 'RGB')
            
        output_path = input_path.replace('_level5_compressed.bin', '_level5_decompressed.png')
        img.save(output_path)
        return output_path

    # --- Utility Methods for Low-Level Bitstream Handling ---

    def int_list_to_binary_string(self, int_list):
        """Converts integer sequence to bitstring with fixed dynamic bit-length."""
        bits = []
        for num in int_list:
            for n in range(self.codelength):
                if num & (1 << (self.codelength - 1 - n)):
                    bits.append('1')
                else:
                    bits.append('0')
        return ''.join(bits)

    def add_code_length_info(self, bitstring):
        """Stores the LZW codelength as metadata in the first byte of the data payload."""
        codelength_info = '{0:08b}'.format(self.codelength)
        return codelength_info + bitstring

    def pad_encoded_data(self, encoded_data):
        """Aligns data to byte boundaries and stores the padding bit-count."""
        if len(encoded_data) % 8 != 0:
            extra_bits = 8 - len(encoded_data) % 8
            encoded_data += '0' * extra_bits
        else:
            extra_bits = 0
        padding_info = '{0:08b}'.format(extra_bits)
        return padding_info + encoded_data

    def get_byte_array(self, padded_encoded_data):
        """Final bit-to-byte conversion for file storage."""
        b = bytearray()
        for i in range(0, len(padded_encoded_data), 8):
            byte = padded_encoded_data[i : i + 8]
            b.append(int(byte, 2))
        return b

    def remove_padding(self, padded_encoded_data):
        """Removes helper bits added during compression."""
        padding_info = padded_encoded_data[:8]
        encoded_data = padded_encoded_data[8:]
        extra_padding = int(padding_info, 2) 
        if extra_padding != 0:
            encoded_data = encoded_data[:-1 * extra_padding]
        return encoded_data

    def extract_code_length_info(self, bitstring):
        """Reads codelength metadata to set the slicing window for integers."""
        codelength_info = bitstring[:8]
        self.codelength = int(codelength_info, 2)
        return bitstring[8:]

    def binary_string_to_int_list(self, bitstring):
        """Reconstructs the LZW integer codes from the raw bitstream."""
        int_codes = []
        for bits in range(0, len(bitstring), self.codelength):
            int_code = int(bitstring[bits: bits + self.codelength], 2)
            int_codes.append(int_code)
        return int_codes