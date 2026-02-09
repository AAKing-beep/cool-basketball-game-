import time
import socket
import json
import threading
from pprint import pprint
from encryption_manager import AesEncryptor
from encryption_manager import RsaEncryptor
from cryptography.hazmat.primitives.asymmetric.rsa \
    import RSAPrivateKey, RSAPublicKey
from database import init_db

SERVER_HOST = 'localhost'
SERVER_PORT = 1304

GAME_TIME_IN_SECONDS = 30

LOG_ENABLED = False

class Server:
    def __init__(self, host=SERVER_HOST, port=SERVER_PORT):
        init_db()
        self.host = host
        self.port = port
        # self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.server_socket = socket.socket()
        self.aes_encryptor = AesEncryptor()
        self.rsa_encryptor = RsaEncryptor()
        self.private_key: RSAPrivateKey = \
            self.rsa_encryptor.generate_private_key()
        self.public_key: RSAPublicKey = \
            self.rsa_encryptor.generate_public_key(self.private_key)
        # self.public_key_bytes: bytes = b""
        self.public_key_pem_bytes: bytes = \
            self.rsa_encryptor.convert_public_key_to_pem(self.public_key)
        self.clients = []
        self.users = {}
        self.lock = threading.Lock()
        self.session = {}

    # def parse_request(self, request):
    #
    #     self.log(f"Received client request: {request}")
    #
    #     # Basic request parsing example
    #     if request.startswith("HELLO"):
    #         return "Hello, welcome to the game server!"
    #     elif request.startswith("QUIT"):
    #         return "Goodbye!"
    #     else:
    #         return "Unknown command"

    # def receive_request(self):
    #     # request, address = self.server_socket.recvfrom(1024)
    #     request, address = self.server_socket.recv(1024)
    #
    #     self.log(f"Received request from {address}")
    #     try:
    #         return json.loads(request.decode()), address
    #     except json.JSONDecodeError:
    #         self.log("Error decoding JSON")
    #         return None, address

    def log(self, *args, use_pprint=False):
        if LOG_ENABLED:
            if use_pprint:
                for arg in args:
                    pprint(arg)
            else:
                print(*args)

    def send_response_to_client(self, response, username, client_socket):
        # self.server_socket.sendto(response.encode(), address)
        self.log(f"Server sends msg to client {username}: {response}")
        if "symmetric_key" not in self.users[username]:
            client_socket.sendall(response.encode())
            return
        encrypted_response_bytes: bytes = self.aes_encryptor.encrypt(response.encode(),
                                   self.users[username]["encryption_nonce"],
                                   self.users[username]["symmetric_key"],
                                   )
        self.log("Server encrypted message to client as hexstring:", encrypted_response_bytes.hex())
        dict_msg_envelope = {"encrypted msg": encrypted_response_bytes.hex()}
        msg_envelope = json.dumps(dict_msg_envelope)
        self.log("Server envelope message to client:")
        self.log(msg_envelope, use_pprint=True)
        msg_envelope_bytes = msg_envelope.encode()
        self.log("Server envelope message to client as hexstring:", msg_envelope_bytes.hex())
        client_socket.sendall(msg_envelope_bytes)


    # Example for fix:
    #   msg={"a": 2}{"a": 2} ==> msg={"a": 2}
    #   msg={"a": 2, "b": {"z": 7}}{"a": 2, "b": {"z": 7}} ==> msg={"a": 2, "b": {"z": 7}}
    def fix_msg(self, msg):
        fixed_msg = msg
        counter = 0
        first_curly_bracket_found = False
        for i in range(len(msg)):
            if msg[i] == "{":
                first_curly_bracket_found = True
                counter = counter + 1
            if msg[i] == "}":
                counter = counter - 1
            if counter == 0 and first_curly_bracket_found:
                fixed_msg = msg[0:i+1]
                break
        return fixed_msg


    # def handle_client(self, address, client_socket):
    def get_client_request(self, username, address, client_socket):
        self.log(f"Waiting for a request from client {address}|")

        data = client_socket.recv(2048)
        msg = data.decode()
        msg = msg.strip()
        self.log(f"Server received from client {address}: {msg}")
        if len(msg) <= 0:
            return ""
        if msg[0] != "{":
            return ""
        msg = self.fix_msg(msg)

        try:
            dict_parsed_json = json.loads(msg)
        except json.JSONDecodeError:
            return ""

        if "encrypted msg" in dict_parsed_json and username is not None:
            encrypted_msg_hexstr = dict_parsed_json["encrypted msg"]
            encrypted_msg_bytes = bytes.fromhex(encrypted_msg_hexstr)
            decrypted_msg_bytes = self.aes_encryptor.decrypt(
                                        encrypted_msg_bytes,
                                        self.users[username]["encryption_nonce"],
                                        self.users[username]["symmetric_key"])
            msg = decrypted_msg_bytes.decode()
            try:
                dict_parsed_json = json.loads(msg)
            except json.JSONDecodeError:
                return ""
            self.log("Decrypted msg from client:")
            self.log(msg, use_pprint=True)
            return msg

        if "username" in dict_parsed_json:
            username = dict_parsed_json["username"]
            symmetric_key_bytes: bytes
            encryption_nonce: bytes

            self.users[username] = {"client_address": (address, client_socket),
                                    "isPlaying": False}

            if "request public key" in dict_parsed_json:
                json_public_key_pem = json.dumps({"public key as pem": self.public_key_pem_bytes.hex()})
                self.send_response_to_client(json_public_key_pem, username, client_socket)

            self.log("Users:\n")
            self.log(self.users, use_pprint=True)

        if "encrypted symmetric key" in dict_parsed_json and "encryption nonce" in dict_parsed_json:

            encrypted_symmetric_key_bytes = bytes.fromhex(dict_parsed_json["encrypted symmetric key"])

            symmetric_key_bytes = \
                self.rsa_encryptor.decrypt_using_private_key(self.private_key, encrypted_symmetric_key_bytes)

            encryption_nonce = bytes.fromhex(dict_parsed_json["encryption nonce"])
            self.users[username] = {"client_address": (address, client_socket),
                                    "isPlaying": False,
                                    "symmetric_key": symmetric_key_bytes,
                                    "encryption_nonce": encryption_nonce
                                    }


        return msg






    def game_logic(self, username1, player1_socket, username2, player2_socket):
        s = ""
        game_state = {
            username1: {"x position": 700, "y position": 600, "points": 0},
            username2: {"x position": 700, "y position": 600, "points": 0},
            "status": "Game in progress",
            "time_left": GAME_TIME_IN_SECONDS  # initial time set to 30 seconds
        }

        start_time = time.time()  # Record the start time of the game
        self.log(f"Game start time: {start_time}")

        self.send_response_to_client(
            json.dumps({"status": "Game Start", "opponent": username2,
                        "time_left": game_state["time_left"]}),
            username1, player1_socket)
        self.send_response_to_client(
            json.dumps({"status": "Game Start", "opponent": username1, "time_left": game_state["time_left"]}),
            username2, player2_socket)

        # Start the game timer in a separate thread
        # timer_thread_for_game_finish = threading.Thread(target=self.game_timer_for_finish,
        #                                args=(game_state, username1, player1_socket, username2, player2_socket))
        # timer_thread_for_game_finish.start()

        time_elapsed = 0

        # Game loop in server
        # while True:
        while game_state["time_left"] > 0:
            # Calculate remaining time
            time_elapsed = time.time() - start_time
            game_state["time_left"] = max(0, GAME_TIME_IN_SECONDS - int(time_elapsed))  # Ensure time doesn't go below 0
            self.log(f'Game time elapsed: {time_elapsed}  Game state time left: {game_state["time_left"]}')
            self.log(GAME_TIME_IN_SECONDS)

            # === Receive move from player 1 ===

            #p1_move, _ = self.receive_request()
            # Receive update from client in game loop (in game_logic())
            raw_data_from_client = self.get_client_request(
                                        username1, self.users[username1]["client_address"], player1_socket)

            self.log(f"In game_logic, received from player1: {raw_data_from_client}")
            try:
                #dict_parsed_json = json.loads(raw_data_from_client)
                player1_data = json.loads(raw_data_from_client)

                self.log(f"Parsed player1_data object from received json: {player1_data}")
                self.log("Player1_data type:", type(player1_data))

                # Update game state for player 1
                # game_state["player1"]["x position"] = player1_data.get("x position", game_state["player1"]["x position"])
                game_state[username1]["x position"] = player1_data.get("x position", game_state[username1]["x position"])
                game_state[username1]["y position"] = player1_data.get("y position", game_state[username1]["y position"])
                game_state[username1]["points"] = player1_data.get("points", game_state[username1]["points"])

                self.log(f"Game state after received update from {username1}:\n{game_state}")

            except json.JSONDecodeError as e:
                self.log("Invalid json received from client", e)


            # === Receive move from player 2 ===

            # player2_move, _ = self.receive_request()
            raw_data_from_client2 = self.get_client_request(
                                            username2,
                                            self.users[username2]["client_address"], player2_socket)
            # player2_data = json.loads(player2_move)

            self.log(f"In game_logic, received from player2: {raw_data_from_client2}")

            try:
                player2_data = json.loads(raw_data_from_client2)

                self.log(f"Parsed player2_data object from received json: {player2_data}")
                self.log("Player2_data type:", type(player2_data))

                # Update game state for player 2
                game_state[username2]["x position"] = player2_data.get("x position", game_state[username2]["x position"])
                game_state[username2]["y position"] = player2_data.get("y position", game_state[username2]["y position"])
                game_state[username2]["points"] = player2_data.get("points", game_state[username2]["points"])

                self.log(f"Game state after received update from {username2}:\n{game_state}")
            except json.JSONDecodeError as e:
                self.log("Invalid json received from client", e)


            # Send updated game state to both players
            self.send_response_to_client(json.dumps(game_state), username1, player1_socket)
            self.send_response_to_client(json.dumps(game_state), username2, player2_socket)

            # # Check if the game should end (time is up or a player quits)
            # if p1_data.get("quit") or p2_data.get("quit") or game_state["time_left"] == 0:
            #     game_state["status"] = "Game Over" if game_state["time_left"] == 0 else "Game ended by player"
            #     self.send_response_to_client(json.dumps(game_state), player1_socket)
            #     self.send_response_to_client(json.dumps(game_state), player2_socket)
            #     break
            if game_state[username1]["points"] > game_state[username2]["points"]:
                s = username1 + " won"
            elif game_state[username1]["points"] < game_state[username2]["points"]:
                s = username2 + " won"
            else  :
                s = "tie"
        self.send_response_to_client(json.dumps({"situation": s}),
                                     username1, player1_socket)
        self.send_response_to_client(json.dumps({"situation": s}),
                                     username2, player2_socket)
        # Ensure the timer thread is finished before closing the game
        # timer_thread_for_game_finish.join()
        self.disconnect_user(username1)
        self.disconnect_user(username2)

    def disconnect_user(self, username):
        with self.lock:
            if username in self.users:
                addr, sock = self.users[username]["client_address"]
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                    sock.close()
                except Exception as e:
                    self.log(f"Error closing connection for {username}: {e}")
                self.users.pop(username, None)
                self.clients = [client for client in self.clients if client[0] != addr]
                self.log(f"{username} has been disconnected and cleaned up.")

    def match_players(self):
        while True:
            time.sleep(0.5)
            with self.lock:
                # if len(self.clients) >= 2:
                if len(self.users) >= 2:


                    list_two_usernames = []
                    count_non_playing = 0
                    for username in self.users:
                        if not self.users[username]["isPlaying"]:
                            list_two_usernames.append(username)
                            count_non_playing += 1
                            if count_non_playing == 2:
                                break

                    if count_non_playing < 2:
                        continue

                    username1 = list_two_usernames[0]
                    username2 = list_two_usernames[1]

                    self.users[username1]["isPlaying"] = True
                    self.users[username2]["isPlaying"] = True

                    player1_addr, player1_socket = self.users[username1]["client_address"]
                    player2_addr, player2_socket = self.users[username2]["client_address"]

                    print(f"Server starts a new game for clients: {username1}, {username2}")
                    # self.send_response_to_client("Game started", username1, player1_socket)
                    # self.send_response_to_client("Game started", username2, player2_socket)
                    # self.get_client_request(player1_addr, player1_socket)
                    # self.get_client_request(player2_addr, player2_socket)

                    # Start the game logic in a new thread
                    game_thread = threading.Thread(target=self.game_logic, args=(username1, player1_socket, username2, player2_socket))
                    game_thread.start()

    def run(self):

        try:
            self.server_socket.bind(('', self.port))
            # self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            print(f"Server started on {self.host}:{self.port}")
            self.server_socket.listen(6)
            print(f"Server is listening")

            # In the background, matching players from the list of players
            match_thread = threading.Thread(target=self.match_players)
            match_thread.start()

            while True:
                client_socket, addr = self.server_socket.accept()

                print(f"Received connection from {addr}")
                with self.lock:
                    if addr not in self.clients:
                        self.clients.append( (addr, client_socket) )
                        print(f"List of clients: {self.clients}")
                        # # Handle the request from the client
                        client_thread = threading.Thread(target=self.get_client_request,
                                                         args=(None, addr, client_socket))
                        client_thread.start()

            # while True:
            #     request, address = self.receive_request()
            #     with self.lock:
            #         if address not in self.clients:
            #             self.clients.append(address)
            #
            #     # Handle the request from the client
            #     client_thread = threading.Thread(target=self.handle_client, args=(address,))
            #     client_thread.start()
        finally:
            if self.server_socket:
                self.server_socket.close()

server = Server(SERVER_HOST, SERVER_PORT)
server.run()


