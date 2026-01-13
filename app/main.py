import sys
import bencodepy
import json
import requests
import socket
import random
import threading
from hashlib import sha1
from binascii import hexlify
from random import randbytes
from math import log,ceil

class PeerMessage:
    def __init__(self, message_id: int, payload: bytes = b''):
        self.message_id = message_id
        self.payload = payload
        self.length = 1 + len(payload)  # 1 byte for message_id + payload length
    
    def to_bytes(self) -> bytes:
        """Serialize the message to bytes for sending over the network."""
        length_prefix = self.length.to_bytes(4, byteorder='big')
        message_id_byte = self.message_id.to_bytes(1, byteorder='big')
        return length_prefix + message_id_byte + self.payload
    
    @classmethod
    def from_bytes(cls, data: bytes) -> 'PeerMessage':
        """Deserialize a message from bytes received from the network."""
        if len(data) < 5:  # Minimum: 4 bytes length + 1 byte message_id
            raise ValueError("Data too short to be a valid PeerMessage")
        
        length = int.from_bytes(data[0:4], byteorder='big')
        message_id = data[4]
        payload = data[5:5+length-1] if length > 1 else b''
        
        return cls(message_id, payload)
    
    @classmethod
    def from_socket(cls, peer_socket) -> 'PeerMessage':
        """Read and deserialize a message directly from a socket."""
        # Read 4-byte length prefix (length of message_id + payload)
        length_data = cls._read_exact(peer_socket, 4)
        length = int.from_bytes(length_data, byteorder='big')
        
        # Read 1-byte message ID

        if length == 0:
            return None # Keep-alive

        message_id = cls._read_exact(peer_socket, 1)[0]
        
        # Read payload (length - 1 because length includes the message_id byte)
        payload_length = length - 1
        payload = cls._read_exact(peer_socket, payload_length) if payload_length > 0 else b''
        
        return cls(message_id, payload)
    
    @staticmethod
    def _read_exact(sock, num_bytes: int) -> bytes:
        """Helper method to read exactly num_bytes from socket."""
        data = b''
        while len(data) < num_bytes:
            chunk = sock.recv(num_bytes - len(data))
            if not chunk:
                raise ConnectionError("Socket closed before receiving complete message")
            data += chunk
        return data
    
    def __repr__(self):
        return f"PeerMessage(id={self.message_id}, length={self.length}, payload_size={len(self.payload)})"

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

def get_peer_list(metainfo_dict_string, info_hash) -> list:
    r = Tracker_GET_request(metainfo_dict_string['announce'],info_hash, metainfo_dict_string['info']['length'])

    decoded_dict = decode_bencode(r.content)
    decoded_dict = bytes_to_str(decoded_dict)

    peers = decoded_dict['peers']

    return [byte_to_ip(peers[6*i:6*(i+1)]) for i in range(len(peers)//6)]

def byte_to_ip(byts) -> str:
    result = ''.join(f"{byts[i]}." if i < 3 else f"{byts[i]}" for i in range(4))
    port_num = str(int.from_bytes(byts[4:],'big'))
    result = result + f":{port_num}"
    return result

def byte_length(i):
    return (i.bit_length() + 7) // 8

def handshake(peer_ip,peer_port,info_hash):
    peer_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    peer_socket.connect((peer_ip,int(peer_port)))
    
    #how do I know integer size in bytes?

    protocol_name = "BitTorrent protocol".encode()
    protocol_length = len(protocol_name).to_bytes(byte_length(len(protocol_name)),'big')
    reserved_bytes = 8*b'\x00'
    peer_id = randbytes(20)

    total_handshake = protocol_length+protocol_name+reserved_bytes+info_hash+peer_id
    peer_socket.sendall(total_handshake)

    response = PeerMessage._read_exact(peer_socket,1+19+8+20+20)
    #response = peer_socket.recv(1+19+8+20+20)
    return response, peer_socket

def setup_peer_connection(peer_socket):
    """Setup happens ONCE per peer connection"""
    # 1. Wait for bitfield (once)
    message = PeerMessage.from_socket(peer_socket)
    while message.message_id != 5:
        message = PeerMessage.from_socket(peer_socket)
    
    # 2. Send interested (once)
    interested_msg = PeerMessage(2)
    peer_socket.sendall(interested_msg.to_bytes())
    
    # 3. Wait for unchoke (once)
    message = PeerMessage.from_socket(peer_socket)
    while message.message_id != 1:
        message = PeerMessage.from_socket(peer_socket)

def download_sub_piece(piece_index, offset, length, peer_socket):

    '''Assume peer_socket has been called with setup_peer_connection'''

    message_payload = piece_index.to_bytes(4, 'big')
    message_payload += offset.to_bytes(4, 'big')
    message_payload += length.to_bytes(4, 'big')

    message = PeerMessage(6,payload=message_payload)

    peer_socket.sendall(message.to_bytes())

    while True:
        message = PeerMessage.from_socket(peer_socket)
        if message is None:
            print(f"keep-alive", file=sys.stderr)
            continue

        if message.message_id == 7: #piece
            break
        elif message.message_id == 0: #choke
            print(f"peer choked us", file=sys.stderr)
            #raise ConnectionError("Peer choked us")

    while message.message_id != 7:
        message = PeerMessage.from_socket(peer_socket)

    #since index and begin are 32 bits (4 bytes), the actual data starts at index 8 of the payload
    block_data = message.payload[8:]
    if len(block_data) != length:
        raise ValueError(f"Expected {length} bytes, got {len(block_data)}")
    return block_data

def download_piece(piece_index, piece_hash, piece_size, metainfo_for_peers):
    peer_list = get_peer_list(metainfo_for_peers[0],metainfo_for_peers[1])

    #pipeline_size = min(len(peer_list), 5)
    pipeline_size = 1
    SUB_PIECE_SIZE = 2**14

    sub_pieces_num = (piece_size+SUB_PIECE_SIZE-1)//SUB_PIECE_SIZE
    sub_piece_left = [min(SUB_PIECE_SIZE, piece_size - i * SUB_PIECE_SIZE) for i in range(sub_pieces_num)]
    sub_piece_values = [0 for i in range(sub_pieces_num)]
    #sub_piece_left[i] - how many bytes left to read for the i'th sub_piece

    peer_socket_list = []

    for i in range(pipeline_size):
        colon_index = peer_list[i].index(':')
        ip_addr = peer_list[i][:colon_index]
        port_num = int(peer_list[i][colon_index+1:])
        response, peer_socket = handshake(ip_addr,port_num,metainfo_for_peers[1])
        setup_peer_connection(peer_socket)
        peer_socket_list.append(peer_socket)

    sub_piece_index = 0

    while sub_piece_index < sub_pieces_num:
        peer_index = random.randint(0,len(peer_socket_list)-1)
        try:
            sub_piece_data = download_sub_piece(piece_index, sub_piece_index*(SUB_PIECE_SIZE),
                                                sub_piece_left[sub_piece_index],peer_socket_list[peer_index])
            sub_piece_values[sub_piece_index] = sub_piece_data
            sub_piece_index += 1
            
            print(f"sub_piece index: {sub_piece_index}", file=sys.stderr)
        except Exception as e:
            print(f"failed in {sub_piece_index}th sub piece: {type(e).__name__}: {e}", file=sys.stderr)
            peer_socket_list[peer_index].close()
            colon_index = peer_list[peer_index].index(':')
            ip_addr = peer_list[peer_index][:colon_index]
            port_num = int(peer_list[peer_index][colon_index+1:])
            response, peer_socket = handshake(ip_addr,port_num,metainfo_for_peers[1])
            setup_peer_connection(peer_socket)
            peer_socket_list[peer_index] = peer_socket

    piece_ = b''.join(sub_piece_values)
    if sha1(piece_).digest() != piece_hash:
        raise ValueError("Hash isn't matching")

    return piece_

data_array = []

def download_piece_wrapper(piece_index, piece_hash, piece_size, metainfo_for_peers):
    global data_array
    data_array[piece_index] = download_piece(piece_index, piece_hash, piece_size, metainfo_for_peers)
    #print(data_array[piece_index])

def main():
    global data_array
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

        for peer in get_peer_list(metainfo_dict_string,info_hash):
            print(peer)

    elif command == "handshake":
        filename = sys.argv[2]
        metainfo_dict_string, info_hash = info_extract(filename)
        try:
            #print(sys.argv[3])
            peer_ip = sys.argv[3][:sys.argv[3].index(':')]
            peer_port = sys.argv[3][sys.argv[3].index(':')+1:]

            #print(handshake(peer_ip,peer_port,info_hash))
            peer_id = hexlify(handshake(peer_ip,peer_port,info_hash)[0][-20:]).decode()
            print(f"Peer ID: {peer_id}")

        except:
            raise ValueError("Invalid arguments")    

    elif command == "download_piece":
        destination_file = sys.argv[3]
        filename = sys.argv[4]
        piece_index = int(sys.argv[5])

        metainfo_dict_string, info_hash = info_extract(filename)
        pieces = metainfo_dict_string['info']['pieces']
        pieces_length = metainfo_dict_string['info']['piece length']
        piece_hashes = [pieces[20*i:20*(i+1)] for i in range(len(pieces)//20)]

        total_length = metainfo_dict_string['info']['length']
        num_pieces = len(piece_hashes)

        if piece_index == num_pieces - 1:  # Last piece
            actual_piece_size = total_length - (piece_index * pieces_length)
        else:
            actual_piece_size = pieces_length

        file_data = download_piece(piece_index,piece_hashes[piece_index],actual_piece_size,(metainfo_dict_string,info_hash))

        with open(destination_file,'wb') as f:
            f.write(file_data)

    elif command == "download":
        destination_file = sys.argv[3]
        filename = sys.argv[4]

        metainfo_dict_string, info_hash = info_extract(filename)
        pieces = metainfo_dict_string['info']['pieces']
        pieces_length = metainfo_dict_string['info']['piece length']
        piece_hashes = [pieces[20*i:20*(i+1)] for i in range(len(pieces)//20)]
        #piece_values = [b'' for i in range(len(piece_hashes))]

        total_length = metainfo_dict_string['info']['length']
        num_pieces = len(piece_hashes)

        data_array = [b'' for i in range(len(piece_hashes))]
        my_threads = []

        for piece_index in range(len(piece_hashes)):
            if piece_index == num_pieces - 1:  # Last piece
                actual_piece_size = total_length - (piece_index * pieces_length)
            else:
                actual_piece_size = pieces_length

            t = threading.Thread(target=download_piece_wrapper,args=[piece_index,piece_hashes[piece_index],actual_piece_size,(metainfo_dict_string,info_hash)])
            my_threads.append(t)

            #file_data = download_piece(piece_index,piece_hashes[piece_index],actual_piece_size,(metainfo_dict_string,info_hash))

        for t in my_threads:
            t.start()

        for t in my_threads:
            t.join()

        with open(destination_file,'wb') as f:
            for piece_data in data_array:
                f.write(piece_data)

        #with open('./'+destination_file,'rb') as f:
            #print(f.read())

    else:
        raise NotImplementedError(f"Unknown command {command}")

if __name__ == "__main__":
    main()