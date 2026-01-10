import sys
import bencodepy
import json
from collections import OrderedDict

# import bencodepy - available if you need it!
# import requests - available if you need it!

def bytes_to_str(data):
    if isinstance(data, bytes):
        try:
            return data.decode('utf-8')
        except UnicodeDecodeError:
            return data.hex()
    elif isinstance(data, dict):
        return {bytes_to_str(k): bytes_to_str(v) for k, v in data.items()}  # ADD RETURN
    elif isinstance(data, list):
        return [bytes_to_str(element) for element in data]
    return data  # Return as-is for int, str, etc.

def decode_bencode(bencoded_value) -> list:
    bc = bencodepy.Bencode(
        #encoding='utf-8'
    )
    result = bc.decode(bencoded_value)
    return result

def main():
    command = sys.argv[1]

    # You can use print statements as follows for debugging, they'll be visible when running tests.
    print("Logs from your program will appear here!", file=sys.stderr)

    if command == "decode":
        bencoded_value = sys.argv[2].encode()
        decoded_value = decode_bencode(bencoded_value)
        print(json.dumps(bytes_to_str(decoded_value)))
    elif command == "info":
        filename = sys.argv[2]
        with open(filename, 'rb') as f:
            metainfo_bytes = f.read()
            metainfo_dict = decode_bencode(metainfo_bytes)
            metainfo_dict_string = bytes_to_str(metainfo_dict)
            
            print(f"Tracker URL: {metainfo_dict_string['announce']}\nLength: {metainfo_dict_string['info']['length']}")

            #print(metainfo_dict_string)

            #print(json.dumps())

    else:
        raise NotImplementedError(f"Unknown command {command}")

if __name__ == "__main__":
    main()