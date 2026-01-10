import sys
import bencodepy
import json
from collections import OrderedDict

# import bencodepy - available if you need it!
# import requests - available if you need it!


def decode_bencode_string(bencoded_string):
    first_colon_index = bencoded_string.find(b":")
    if first_colon_index == -1:
        raise ValueError("Invalid encoded value")
    try:
        return bencoded_string[first_colon_index+1:first_colon_index+1+int(bencoded_string[:first_colon_index])]
    except Exception:
        raise ValueError("Invalid encoded value")

def decode_bencode_integer(bencoded_integer):
    first_i = bencoded_integer.find(b'i')
    first_e = bencoded_integer.find(b'e')
    if first_i < first_e:
        return int(bencoded_integer[first_i+1:first_e])
    else:
        raise ValueError("Invalid encoded value")

def decode_bencode(bencoded_value) -> list:
    bc = bencodepy.Bencode(
        encoding='utf-8'
    )
    result = bc.decode(bencoded_value)
    return result

    if chr(bencoded_value[0]).isdigit() or bencoded_value[0:1] == b'i':
        return result[0] # if type(result[0]) is int else result[0].decode()
    else:
        return result
        #return [x if type(x) is int else x.decode() for x in result]

    if chr(bencoded_value[0]).isdigit():
        return decode_bencode_string(bencoded_value)
        #first_colon_index = bencoded_value.find(b":")
        #if first_colon_index == -1:
        #    raise ValueError("Invalid encoded value")
        #return bencoded_value[first_colon_index+1:]
    elif bencoded_value[0:1] == b'i' and bencoded_value[-1:] == b'e':
        #print(bencoded_value.decode(), len(bencoded_value.decode()))
        #return int(bencoded_value.decode()[1:-1])
        return decode_bencode_integer(bencoded_value)
    elif bencoded_value[0:1] == b'l' and bencoded_value[-1:] == b'e':
        bencoded_value = bencoded_value[1:-1]
        print(bencoded_value)
        print(type(bencoded_value))
        result = []

        while len(bencoded_value) > 0:
            if chr(bencoded_value[0]).isdigit():
                decoded_value = decode_bencode_string(bencoded_value)
                result.append(decoded_value)
                bencoded_value = bencoded_value[bencoded_value.find(decoded_value)+len(decoded_value):]

            elif bencoded_value[0:1] == b'i':
                decoded_value = decode_bencode_integer(bencoded_value)
                print(f"decoded value integer : {decoded_value}")
                result.append(decoded_value)
                bencoded_value = bencoded_value[bencoded_value.find(decoded_value.encoded())+1+len(str(decoded_value)):]
            else:
                raise ValueError("Invalid encoded value")
            print(bencoded_value)
            print(type(bencoded_value))

    else:
        raise NotImplementedError("Program doesn't recognize this type")


def main():
    command = sys.argv[1]

    # You can use print statements as follows for debugging, they'll be visible when running tests.
    print("Logs from your program will appear here!", file=sys.stderr)

    if command == "decode":
        bencoded_value = sys.argv[2].encode()

        decoded_value = decode_bencode(bencoded_value)
        print(json.dumps(decoded_value))

        #print(json.dumps(decode_bencode(bencoded_value), default=bytes_to_str))
    else:
        raise NotImplementedError(f"Unknown command {command}")


if __name__ == "__main__":
    main()