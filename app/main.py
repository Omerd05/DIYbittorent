import sys
import bencodepy
import json
import requests
from hashlib import sha1
from binascii import hexlify

# import requests - available if you need it!

def bytes_to_str(data):
    if isinstance(data, bytes):
        try:
            return data.decode('utf-8')
        except UnicodeDecodeError:
            return data
            #return data.hex()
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

def encode_bencode(value) -> str:
    result = bencodepy.encode(value)
    return result

def info_extract(filename):
    try:
        with open(filename, 'rb') as f:
            metainfo_bytes = f.read()
            metainfo_dict = decode_bencode(metainfo_bytes)
            metainfo_dict_string = bytes_to_str(metainfo_dict)
            info_hash = sha1(encode_bencode(metainfo_dict[b'info'])).digest()
            return metainfo_dict_string, info_hash
    except:
        print(f"Invalid filename: {filename}")

def info_print(metainfo_dict_string, info_hash):
    print(f"Tracker URL: {metainfo_dict_string['announce']}\nLength: {metainfo_dict_string['info']['length']}" \
        f"\nInfo Hash: {info_hash}")
    pieces_length = metainfo_dict_string['info']['piece length']
    pieces = metainfo_dict_string['info']['pieces']
    piece_hashes = [hexlify(pieces[20*i:20*(i+1)]).decode() for i in range(len(pieces)//20)]
    print(f"Piece Length: {pieces_length}")
    print("Piece Hashes:")
    for piece_hash in piece_hashes:
        print(piece_hash)

def Tracker_GET_request(tracker_url, info_hash, left, peer_id=B"A"*20, port=6881, uploaded=0,downloaded=0, compact=1):
    payload = {'info_hash':info_hash,'peer_id':peer_id,'port':port,'uploaded':uploaded,'downloaded':downloaded,'left':left,'compact':compact}
    r = requests.get(tracker_url,params=payload)
    return r

def byte_to_ip(byts) -> str:
    #print(hexlify(byts))
    result = ''.join(f"{byts[i]}." if i < 3 else f"{byts[i]}" for i in range(4))
    #print(f"{byts[-2]},{byts[-1]}")
    #print(byts[-2]*256)#+byts[-1])
    #print(hexlify(byts))
    #print(byts[4:])
    #print(str(int.from_bytes(byts[4:],'big')))
    port_num = str(int.from_bytes(byts[4:],'big'))
    result = result + f":{port_num}"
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
            metainfo_dict_string, info_hash = info_extract(filename)
            info_print(metainfo_dict_string, hexlify(info_hash).decode())
    elif command == "peers":
        filename = sys.argv[2]
        metainfo_dict_string, info_hash = info_extract(filename)
        r = Tracker_GET_request(metainfo_dict_string['announce'],info_hash, metainfo_dict_string['info']['length'])
        
        decoded_dict = decode_bencode(r.content)
        decoded_dict = bytes_to_str(decoded_dict)

        peers = decoded_dict['peers']

        for i in range(len(peers)//6):
            print(byte_to_ip(peers[6*i:6*(i+1)]))

    else:
        raise NotImplementedError(f"Unknown command {command}")

if __name__ == "__main__":
    main()