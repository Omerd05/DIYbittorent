import sys
import bencodepy
import json
import requests
import socket
from hashlib import sha1
from binascii import hexlify
from random import randbytes
from math import log,ceil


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
    result = ''.join(f"{byts[i]}." if i < 3 else f"{byts[i]}" for i in range(4))
    port_num = str(int.from_bytes(byts[4:],'big'))
    result = result + f":{port_num}"
    return result

def byte_length(i):
    return (i.bit_length() + 7) // 8

def handshake(peer_ip,peer_port,info_hash):
    peer_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    #peer_socket.bind(('localhost', 6881))

    peer_socket.connect((peer_ip,int(peer_port)))
    #peer_socket.bind((peer_ip,int(peer_port)))
    
    #how do I know integer size in bytes?

    protocol_name = "BitTorrent protocol".encode()
    protocol_length = len(protocol_name).to_bytes(byte_length(len(protocol_name)),'big')
    reserved_bytes = 8*b'\x00'
    peer_id = randbytes(20)

    total_handshake = protocol_length+protocol_name+reserved_bytes+info_hash+peer_id
    peer_socket.sendall(total_handshake)

    response = peer_socket.recv(1+19+8+20+20)
    return response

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
    elif command == "handshake":
        filename = sys.argv[2]
        metainfo_dict_string, info_hash = info_extract(filename)
        try:
            #print(sys.argv[3])
            peer_ip = sys.argv[3][:sys.argv[3].index(':')]
            peer_port = sys.argv[3][sys.argv[3].index(':')+1:]

            #print(handshake(peer_ip,peer_port,info_hash))
            peer_id = hexlify(handshake(peer_ip,peer_port,info_hash)[-20:]).decode()
            print(f"Peer ID: {peer_id}")

        except:
            raise ValueError("Invalid arguments")    

    else:
        raise NotImplementedError(f"Unknown command {command}")

if __name__ == "__main__":
    main()