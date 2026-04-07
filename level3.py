import os
import math
from PIL import Image
import numpy as np

class Level3LZW:
    def __init__(self, filename):
        """Initialize Level 3 coder. 
        Dictionary size is 512 because differential values range from -255 to +255."""
        self.filename = filename
        self.codelength = None
        self.dict_size_initial = 512 

    def calculate_entropy(self, data):
        """Calculates the Shannon Entropy of the differential data.
        Lower entropy here proves that Differential Encoding makes the data more predictable."""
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
        """PRE-PROCESSING: Calculates the difference (delta) between neighboring pixels.
        Instead of saving '200, 201', we save '200, +1'. This concentrates values around zero."""
        N, M = arr.shape
        darr = np.zeros((N, M), dtype=np.int32)
        
        # Reference pixel (starting point)
        darr[0, 0] = arr[0, 0]
        
        # Vertical difference for the first column
        for i in range(1, N):
            darr[i, 0] = int(arr[i, 0]) - int(arr[i-1, 0])
            
        # Horizontal difference for all rows
        for i in range(N):
            for j in range(1, M):
                darr[i, j] = int(arr[i, j]) - int(arr[i, j-1])
        
        # Offset by +255 to eliminate negative numbers for the LZW dictionary
        return darr.flatten() + 255

    def reconstruct_diff_array(self, flat_diff, shape):
        """POST-PROCESSING: Reverses the differential encoding to restore original pixel values."""
        N, M = shape
        # Remove the +255 offset to get original deltas
        darr = (np.array(flat_diff) - 255).reshape((N, M))
        arr = np.zeros((N, M), dtype=np.int32)
        
        arr[0, 0] = darr[0, 0]
        
        # Reconstruct vertical references
        for i in range(1, N):
            arr[i, 0] = darr[i, 0] + arr[i-1, 0]
            
        # Reconstruct horizontal values by adding the deltas back
        for i in range(N):
            for j in range(1, M):
                arr[i, j] = darr[i, j] + arr[i, j-1]
        
        # Clip values to ensure they stay within valid 0-255 grayscale range
        return np.clip(arr, 0, 255).astype(np.uint8)

    def encode_image(self, data_list):
        """Core LZW Encoder: Converts sequences of 'deltas' into dictionary indices."""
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
        
        # Dynamically set bit-length for the binary output
        self.codelength = math.ceil(math.log2(dict_size)) if dict_size > 1 else 1
        return result

    def decode_image(self, encoded_values):
        """Core LZW Decoder: Rebuilds the delta sequence from binary codes."""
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
                raise ValueError('Bad compressed code')
            result.extend(entry)
            dictionary[dict_size] = w + [entry[0]]
            dict_size += 1
            w = entry
        return result

    def compress(self):
        """Full Compression Pipeline: Image -> Diff -> LZW -> Binary File."""
        img = Image.open(self.filename).convert('L')
        arr = np.array(img)
        shape = arr.shape
        
        # Pre-process data to reduce entropy
        diff_flat = self.get_diff_array(arr).tolist()
        
        entropy = self.calculate_entropy(diff_flat)
        encoded_ints = self.encode_image(diff_flat)
        encoded_bits = self.int_list_to_binary_string(encoded_ints)
        
        # Embed image dimensions as metadata string (e.g., "256,256|")
        shape_info = f"{shape[0]},{shape[1]}|"
        shape_bits = ''.join(format(ord(i), '08b') for i in shape_info)
        
        full_bits = shape_bits + self.add_code_length_info(encoded_bits)
        padded_bits = self.pad_encoded_data(full_bits)
        byte_array = self.get_byte_array(padded_bits)

        output_path = self.filename + '_level3_compressed.bin'
        with open(output_path, 'wb') as out_file:
            out_file.write(bytes(byte_array))

        # Statistical analysis for the report
        uncompressed_size = os.path.getsize(self.filename)
        compressed_size = len(byte_array)
        compression_ratio = uncompressed_size / compressed_size if compressed_size != 0 else 0
        avg_code_length = (compressed_size * 8) / len(encoded_ints) if len(encoded_ints) != 0 else 0

        return output_path, entropy, avg_code_length, compression_ratio, uncompressed_size, compressed_size

    # --- Standard Binary Formatting Utilities ---

    def int_list_to_binary_string(self, int_list):
        """Converts integers to fixed-width binary strings."""
        bits = []
        for num in int_list:
            for n in range(self.codelength):
                if num & (1 << (self.codelength - 1 - n)):
                    bits.append('1')
                else:
                    bits.append('0')
        return ''.join(bits)

    def add_code_length_info(self, bitstring):
        """Adds 8-bit header defining the LZW bit-length."""
        codelength_info = '{0:08b}'.format(self.codelength)
        return codelength_info + bitstring

    def pad_encoded_data(self, encoded_data):
        """Ensures the bitstream is byte-aligned (multiple of 8)."""
        if len(encoded_data) % 8 != 0:
            extra_bits = 8 - len(encoded_data) % 8
            encoded_data += '0' * extra_bits
        else:
            extra_bits = 0
        padding_info = '{0:08b}'.format(extra_bits)
        return padding_info + encoded_data

    def get_byte_array(self, padded_encoded_data):
        """Final conversion from bitstring to writeable bytearray."""
        b = bytearray()
        for i in range(0, len(padded_encoded_data), 8):
            byte = padded_encoded_data[i : i + 8]
            b.append(int(byte, 2))
        return b