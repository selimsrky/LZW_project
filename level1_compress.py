import csv

def lzw_encode_to_csv(data, output_csv="lzw_encoding_steps.csv"):
    """
    Level 1 Encoder: Compresses text and logs the dictionary evolution to a CSV.
    The CSV helps visualize how new sequences are mapped to new codes.
    """
    # 1. Initialize dictionary with single characters (ASCII 0-255)
    lookup_table = {chr(i): i for i in range(256)}
    next_available_code = 256
    
    current_pattern = ""
    compressed_indices = []
    
    # Track history for CSV export: [Sequence, Assigned_Code]
    dict_history = [[char, code] for char, code in lookup_table.items()]

    for char in data:
        potential_pattern = current_pattern + char
        
        if potential_pattern in lookup_table:
            # Pattern exists, keep building
            current_pattern = potential_pattern
        else:
            # Found a new pattern! 
            # Output the code for the last known pattern
            compressed_indices.append(lookup_table[current_pattern])
            
            # Add new pattern to dictionary
            lookup_table[potential_pattern] = next_available_code
            dict_history.append([potential_pattern, next_available_code])
            
            next_available_code += 1
            current_pattern = char

    # Catch the last remaining pattern in the buffer
    if current_pattern:
        compressed_indices.append(lookup_table[current_pattern])

    # 2. Export the dictionary growth to CSV for analysis
    with open(output_csv, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['Pattern/Sequence', 'Assigned_LZW_Code'])
        writer.writerows(dict_history)

    return compressed_indices

# Example Execution
raw_input = "ABRACADABRA"
encoded_output = lzw_encode_to_csv(raw_input)
print(f"Encoded Indices: {encoded_output}")