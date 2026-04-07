import os
import math
import tkinter as tk
from tkinter import filedialog, messagebox
from io import StringIO

class LZWCoding:
    def __init__(self, filename, data_type="text"):
        """Initialize the coder with filename and data type (default is text)."""
        self.filename = filename
        self.data_type = data_type
        self.codelength = None # Will be calculated dynamically based on dictionary size
        self.dict_size_initial = 256 # Standard ASCII base size

    def calculate_entropy(self, data):
        """Calculates the Shannon Entropy to measure the randomness/information density of the data."""
        counts = {}
        # Count frequency of each symbol in the input data
        for symbol in data:
            counts[symbol] = counts.get(symbol, 0) + 1
        
        entropy = 0
        total = len(data)
        if total == 0: return 0
        
        # Apply the Shannon entropy formula: H(x) = -sum(p(x) * log2(p(x)))
        for count in counts.values():
            p = count / total
            entropy -= p * math.log2(p)
        return entropy

    def compress_text_file(self):
        """Main process to read text, compress it using LZW, and save as a binary file."""
        with open(self.filename, 'r', encoding='utf-8', errors='ignore') as in_file:
            text = in_file.read()

        # Calculate metrics before compression
        entropy = self.calculate_entropy(text)
        
        # Step 1: Perform LZW Encoding (Integer sequence generation)
        encoded_text_as_integers = self.encode(text)
        
        # Step 2: Convert integers to a raw binary string based on dynamic bit-length
        encoded_text = self.int_list_to_binary_string(encoded_text_as_integers)
        
        # Step 3: Embed bit-length metadata into the string
        encoded_text = self.add_code_length_info(encoded_text)
        
        # Step 4: Add padding to ensure the bitstream aligns with 8-bit bytes
        padded_encoded_text = self.pad_encoded_data(encoded_text)
        
        # Step 5: Convert the bitstream into a real byte array for storage
        byte_array = self.get_byte_array(padded_encoded_text)

        # Output the result as a .bin file
        output_path = self.filename + '_compressed.bin'
        with open(output_path, 'wb') as out_file:
            out_file.write(bytes(byte_array))

        # Calculate performance metrics
        uncompressed_size = len(text)
        compressed_size = len(byte_array)
        compression_ratio = uncompressed_size / compressed_size if compressed_size != 0 else 0
        # Average bits used per original character
        avg_code_length = (compressed_size * 8) / len(encoded_text_as_integers) if len(encoded_text_as_integers) != 0 else 0

        return output_path, entropy, avg_code_length, compression_ratio, uncompressed_size, compressed_size

    def decompress_text_file(self, input_path):
        """Reads a binary file, reverses LZW steps, and restores the original text."""
        with open(input_path, 'rb') as in_file:
            compressed_data = in_file.read()

        # Convert bytes back into a long string of '0's and '1's
        bit_string = StringIO()
        for byte in compressed_data:
            bits = bin(byte)[2:].rjust(8, '0')
            bit_string.write(bits)
        bit_string = bit_string.getvalue()

        # Reverse pre-processing: Remove padding and extract bit-length info
        bit_string = self.remove_padding(bit_string)
        bit_string = self.extract_code_length_info(bit_string)
        
        # Convert bitstream back to integer codes
        encoded_text = self.binary_string_to_int_list(bit_string)
        
        # Perform LZW Decoding to reconstruct the original symbols
        decompressed_text = self.decode(encoded_text)

        output_path = input_path.replace('_compressed.bin', '_decompressed.txt')
        with open(output_path, 'w', encoding='utf-8', errors='ignore') as out_file:
            out_file.write(decompressed_text)

        return output_path

    def encode(self, uncompressed_data):
        """The core LZW encoding algorithm: builds a dynamic dictionary to find repeating patterns."""
        dict_size = self.dict_size_initial
        # Initialize dictionary with individual ASCII characters
        dictionary = {chr(i): i for i in range(dict_size)}
        w = '' # Current matching sequence
        result = [] # Compressed output codes
        
        for k in uncompressed_data:
            wk = w + k
            if wk in dictionary:
                w = wk # If sequence exists, continue matching longer string
            else:
                result.append(dictionary[w]) # Output the code for current sequence
                dictionary[wk] = dict_size # Add new pattern to dictionary
                dict_size += 1 # Increment dictionary index
                w = k # Start new sequence with the current character
        if w:
            result.append(dictionary[w])
        
        # Calculate how many bits are needed to represent the largest index in dictionary
        self.codelength = math.ceil(math.log2(dict_size)) if dict_size > 1 else 1
        return result

    def decode(self, encoded_values):
        """The core LZW decoding algorithm: reconstructs the dictionary while translating codes back."""
        dict_size = self.dict_size_initial
        # Initialize reverse dictionary (Code -> Symbol)
        dictionary = {i: chr(i) for i in range(dict_size)}
        result = StringIO()
        
        if not encoded_values:
            return ""
            
        # Get the first character and start reconstruction
        w = chr(encoded_values.pop(0))
        result.write(w)
        for k in encoded_values:
            if k in dictionary:
                entry = dictionary[k]
            elif k == dict_size:
                # Handle special LZW case (ScWSc) where code is not yet in dictionary
                entry = w + w[0]
            else:
                raise ValueError('Bad compressed k: %s' % k)
            
            result.write(entry)
            # Add the new sequence back into the dictionary to stay synced with encoder
            dictionary[dict_size] = w + entry[0]
            dict_size += 1
            w = entry
        return result.getvalue()

    def int_list_to_binary_string(self, int_list):
        """Converts a list of integers into a continuous bitstring based on calculated codelength."""
        bits = []
        for num in int_list:
            for n in range(self.codelength):
                # Use bit manipulation to extract each bit from the integer
                if num & (1 << (self.codelength - 1 - n)):
                    bits.append('1')
                else:
                    bits.append('0')
        return ''.join(bits)

    def add_code_length_info(self, bitstring):
        """Stores the bit-length info in the first 8 bits of the file as metadata."""
        codelength_info = '{0:08b}'.format(self.codelength)
        return codelength_info + bitstring

    def pad_encoded_data(self, encoded_data):
        """Adds extra bits at the end of the bitstream to make its length a multiple of 8."""
        if len(encoded_data) % 8 != 0:
            extra_bits = 8 - len(encoded_data) % 8
            encoded_data += '0' * extra_bits
        else:
            extra_bits = 0
        # Store the number of padding bits in the metadata header
        padding_info = '{0:08b}'.format(extra_bits)
        return padding_info + encoded_data

    def get_byte_array(self, padded_encoded_data):
        """Converts the '0101' string into an actual bytearray (raw binary data)."""
        b = bytearray()
        for i in range(0, len(padded_encoded_data), 8):
            byte = padded_encoded_data[i : i + 8]
            b.append(int(byte, 2))
        return b

    def remove_padding(self, padded_encoded_data):
        """Extracts the padding info from header and removes trailing bits."""
        padding_info = padded_encoded_data[:8]
        encoded_data = padded_encoded_data[8:]
        extra_padding = int(padding_info, 2) 
        if extra_padding != 0:
            encoded_data = encoded_data[:-1 * extra_padding]
        return encoded_data

    def extract_code_length_info(self, bitstring):
        """Reads the first 8 bits to set the correct codelength for decompression."""
        codelength_info = bitstring[:8]
        self.codelength = int(codelength_info, 2)
        return bitstring[8:]

    def binary_string_to_int_list(self, bitstring):
        """Slices the bitstream into chunks of 'codelength' and converts back to integers."""
        int_codes = []
        for bits in range(0, len(bitstring), self.codelength):
            int_code = int(bitstring[bits: bits + self.codelength], 2)
            int_codes.append(int_code)
        return int_codes