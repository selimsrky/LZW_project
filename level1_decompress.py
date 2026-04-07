import csv

def lzw_decode_from_csv(codes, output_csv="lzw_decoding_steps.csv"):
    """
    Level 1 Decoder: Reconstructs text from LZW indices.
    Rebuilds the dictionary dynamically just like the encoder did.
    """
    if not codes:
        return ""

    # 1. Initialize the starting dictionary (Base ASCII)
    rebuild_table = {i: chr(i) for i in range(256)}
    next_available_code = 256
    
    # History for CSV visualization
    decode_history = [[code, char] for code, char in rebuild_table.items()]
    
    # Start decoding with the first code
    first_code = codes.pop(0)
    current_string = rebuild_table[first_code]
    decoded_output = [current_string]
    previous_string = current_string

    for code in codes:
        if code in rebuild_table:
            entry = rebuild_table[code]
        elif code == next_available_code:
            # Special LZW case: sequence + first_char_of_sequence
            entry = previous_string + previous_string[0]
        else:
            raise ValueError(f"Invalid LZW code detected: {code}")

        decoded_output.append(entry)

        # 2. Update dictionary based on previous and current string
        new_sequence = previous_string + entry[0]
        rebuild_table[next_available_code] = new_sequence
        decode_history.append([next_available_code, new_sequence])
        
        next_available_code += 1
        previous_string = entry

    # 3. Save the reconstructed dictionary to CSV
    with open(output_csv, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['Code', 'Recovered_Pattern'])
        writer.writerows(decode_history)

    return "".join(decoded_output)

# Example Execution (Using the result from ABRACADABRA)
test_codes = [65, 66, 82, 65, 67, 256, 68, 259, 65]
final_text = lzw_decode_from_csv(test_codes)
print(f"Decoded Text: {final_text}")