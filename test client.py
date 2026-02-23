
import socket
import json
import threading
import pygame
import ball
import basket
from pprint import pprint
from encryption_manager import AesEncryptor
from encryption_manager import RsaEncryptor
from typing import Dict, Union

SERVER_HOST = "127.0.0.1"
SERVER_PORT = 33973

IS_ENCRYPTION_ENABLED = True
LOG_ENABLED = True


class Client:
    def __init__(self, server_host=SERVER_HOST, server_port=SERVER_PORT):
        self.server_host = server_host
        self.server_port = server_port
        self.client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)  # TCP socket
        self.client_socket.settimeout(2.0)  # Set a timeout for non-blocking communication

        self.is_in_encrypted_session = False
        self.aes_encryptor = AesEncryptor()
        self.encryption_nonce = self.aes_encryptor.generate_nonce()
        self.encryption_symmetric_key = self.aes_encryptor.generate_symmetric_key()

        self.rsa_encryptor = RsaEncryptor()

        self.player = "--"
        self.opponent: str = "--"

        # self.x_pos = 0
        # self.y_pos = 0
        # self.radius = 0
        # self.color = (255, 0, 0)  # Default color (Red)
        self.points = 0
        self.opponent_points = 0
        self.opponent_ball_pos = {"x": 0, "y": 0}

        self.wall_thickness = 10
        self.mouse_trajectory = []

        # Screen settings
        self.WIDTH = 700
        self.HEIGHT = 600
        self.screen = pygame.display.set_mode([self.WIDTH, self.HEIGHT])
        self.BLACK = (0, 0, 0)
        self.WHITE = (255, 255, 255)
        self.GREEN = (0, 255, 0)
        self.RED = (255, 0, 0)
        self.fps = 60
        self.ball_player = None
        self.initialize_player_ball()
        self.holding_ball = False
        self.background = pygame.image.load("background.png")
        self.background_rect = self.background.get_rect(topleft=(-300, 0))
        self.basket_image = pygame.image.load("basket.jpeg")
        # def __init__(self, pygame_screen, screen_height, screen_width,
        #         mouse_trajectory, wall_thickness,
        #         x_pos, y_pos, radius, color, mass, retention, y_speed, x_speed, id, friction):

        self.ball_opponent = ball.Ball(pygame_screen=self.screen,
                                       screen_height=self.HEIGHT,
                                       screen_width=self.WIDTH,
                                       mouse_trajectory=self.mouse_trajectory,
                                       wall_thickness=self.wall_thickness,
                                       x_pos=700,
                                       y_pos=500,
                                       radius=30,
                                       color='cyan',
                                       retention=0.75,
                                       y_speed=0,
                                       x_speed=0,
                                       friction=0.02)
        self.basket = basket.Basket(50, 200, "green")
        # Game state
        self.running = True
        self.game_ended = False
        self.network_thread = None
        self.server_raw_data = ""
        self.server_parsed_json_data = {}
        self.time_left_in_seconds = 30
        self.save_time_left_in_seconds = 30
        self.situation = ""
        self.public_key: bytes = b""

    # def log(self, *args, **kwargs):
    #     if LOG_ENABLED:
    #         print(*args, **kwargs)

    def log(self, *args, use_pprint=False):
        if LOG_ENABLED:
            if use_pprint:
                for arg in args:
                    pprint(arg)
            else:
                print(*args)

    def initialize_player_ball(self):
        self.ball_player = ball.Ball(self.screen, self.HEIGHT, self.WIDTH, self.mouse_trajectory,
                                     self.wall_thickness, 600, 500, 30, 'orange',  0.75, 0, 0,  0.02)

    def connect_to_server(self):
        try:
            self.client_socket.connect((self.server_host, self.server_port))
            self.log("Connected to server")
        except socket.error as e:
            self.log(f"Connection failed: {e}")
            self.running = False

    def send(self, data):
        try:
            message = json.dumps(data)
            self.log("Client message string to server is:", message)
            message_bytes = message.encode()
            self.log("Client message as hexstring:", message_bytes.hex())
            if self.is_in_encrypted_session:
                encrypted_msg_bytes = self.aes_encryptor.encrypt(
                    message_bytes, self.encryption_nonce, self.encryption_symmetric_key)
                self.log("Client encrypted message to server as hexstring:", encrypted_msg_bytes.hex())
                dict_msg_envelope = {"encrypted msg": encrypted_msg_bytes.hex()}
                msg_envelope = json.dumps(dict_msg_envelope)
                self.log("Client envelope message to server:")
                self.log(msg_envelope)
                msg_envelope_bytes = msg_envelope.encode()
                self.log("Client envelope message to server as hexstring:", msg_envelope_bytes.hex())
                self.client_socket.sendall(msg_envelope_bytes)
            else:
                self.client_socket.sendall(message_bytes)
        except socket.error as e:
            self.log(f"Error sending data: {e}")

    def receive(self):
        try:
            if not self.client_socket:
                self.log("In receive(). We have not self.client_socket")
                return None

            data = self.client_socket.recv(2048)
            self.log(f"Raw data from server: {data}")


            if not data:
                self.log("receive() returns none")
                return None
            #if "public key as pem" in data_json and data_json["public key as pem"]:
                #return data
            self.server_raw_data = data

            if not self.is_in_encrypted_session:
                # dict_json_response_from_server = []
                # try:
                    # dict_json_response_from_server = json.loads(data.decode())
                    # self.log("In received(). dict_json_response_from_server=", dict_json_response_from_server)
                # except ValueError as e:
                #     self.log("In receive(). valueError exception thrown")
                #     return None
                # return dict_json_response_from_server
                response_from_server: str = data.decode()
                self.log("In receive(). response_from_server is: ", response_from_server)
                return response_from_server
            self.log("Decrypted msg from server:")
            dict_envelope_msg: dict = {}
            try:
                self.log("In receive(). parsing dict_envelope_msg")
                dict_envelope_msg = json.loads(data.decode())
            except ValueError as e:
                self.log("In receive(). parsing dict_envelope_msg failed")
                return None

            decrypted_data: str = ""
            if "encrypted msg" not in dict_envelope_msg:
                self.log("In receive(). encrypted msg key not in dict_envelope_msg")
                return None

            cipher_msg_hexstr = dict_envelope_msg["encrypted msg"]
            cipher_msg_bytes = bytes.fromhex(cipher_msg_hexstr)
            decrypted_msg_bytes = self.aes_encryptor.decrypt(
                cipher_msg_bytes,
                self.encryption_nonce,
                self.encryption_symmetric_key)
            decrypted_data_str: str = decrypted_msg_bytes.decode()
            dict_parsed_json: dict = {}
            try:
                dict_parsed_json = json.loads(decrypted_data_str)

            except json.JSONDecodeError:
                return ""
            self.server_raw_data = decrypted_data_str

            self.log(decrypted_data_str)
            return dict_parsed_json

        except socket.timeout:
            #self.log("In receive(). socket timeout")
            return None
        except json.JSONDecodeError as e:
            self.log(f"Error decoding JSON: {e}")
        except Exception:
            self.log("In receive().exception raised")
            return None

        return None

    # Example of msg from server:
    #   {"amir": {"x position": 600, "y position": 503.0, "points": 0},
    #    "eli": {"x position": 600, "y position": 503.0, "points": 0},
    #    "status": "Game in progress", "time_left": 30}

    def network_handler(self):
        while not self.game_ended:
            # parsed_json_data = self.receive()
            parsed_json_data: Dict[str, Union[dict, str]] = self.receive()
            if parsed_json_data:
                self.server_parsed_json_data = parsed_json_data
                if "time_left" in self.server_parsed_json_data:
                    self.time_left_in_seconds = self.server_parsed_json_data["time_left"]
                if "opponent" in self.server_parsed_json_data:
                    self.opponent = self.server_parsed_json_data["opponent"]
                if self.opponent in self.server_parsed_json_data:
                    self.opponent_points = self.server_parsed_json_data[self.opponent]["points"]
                    self.opponent_ball_pos["x"] = self.server_parsed_json_data[self.opponent]["x position"]
                    self.opponent_ball_pos["y"] = self.server_parsed_json_data[self.opponent]["y position"]
                    self.log(
                        f'Received opponent position: {self.opponent_ball_pos["x"]}, {self.opponent_ball_pos["y"]}')
                # if "situation" in self.server_parsed_json_data:
                # self.situation = self.server_parsed_json_data["situation"]

    def initialize_screen(self):
        pygame.init()
        self.screen = pygame.display.set_mode((self.WIDTH, self.HEIGHT))
        pygame.display.set_caption("Basketball Game")
        self.clock = pygame.time.Clock()

    def draw_text(self, text, font, color, x, y):
        img = font.render(text, True, color)
        self.screen.blit(img, (x, y))



    def draw_basket(self, x, y, width, height, color):
        pygame.draw.rect(self.screen, color, (x, y, width, height))


    def waiting_for_game(self):

        print("Waiting for game...")

        self.initialize_screen()
        font = pygame.font.SysFont("Arial", 30)

        printed_game_started = False
        is_wait_for_game = True
        while is_wait_for_game:
            self.screen.fill(self.WHITE)

            if self.server_parsed_json_data.get("status") == "Game in progress":
                self.log("Server is busy with a game in progress...")
                self.draw_text("Server is busy with a game in progress...", font, self.BLACK, self.WIDTH // 2 - 100,
                               self.HEIGHT // 2 - 20)
            elif self.server_parsed_json_data.get("status") == "Game Start":
                if not printed_game_started:
                    print("Game started")
                    printed_game_started = True
                self.draw_text("Game started!", font, self.BLACK, self.WIDTH // 2 - 100, self.HEIGHT // 2 - 20)
                is_wait_for_game = False
            else:
                self.draw_text("Waiting for game...", font, self.BLACK, self.WIDTH // 2 - 100, self.HEIGHT // 2 - 20)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    #is_wait_for_game = False
                    exit(1)
                    #return

            self.clock.tick(self.fps)
            pygame.display.flip()

    def main_game_loop(self):

        self.log("Started game loop")

        while self.running:

            self.screen.fill(self.BLACK)
            self.screen.blit(self.background, self.background_rect)

            font = pygame.font.SysFont("Arial", 30)
            self.draw_text(f"Player Points: {self.points}", font, self.WHITE, 10, 10)
            self.draw_text(f"Time left: {self.time_left_in_seconds}", font, self.WHITE, 200, 10)
            self.draw_text(f"Opponent points: {self.opponent_points}", font, self.WHITE, 70, 40)
            self.draw_text(f"Player: {self.player}", font, self.WHITE, 350, 10)
            self.draw_text(f"Opponent: {self.opponent}", font, self.WHITE, 500, 10)

            # self.screen.blit(self.basket_image, self.basket.rect())

            mouse_coords = pygame.mouse.get_pos()
            self.mouse_trajectory.append(mouse_coords)
            if len(self.mouse_trajectory) > 20:
                self.mouse_trajectory.pop(0)
            self.ball_player.x_push, self.ball_player.y_push = self.ball_player.calc_motion_vector()

            self.ball_player.draw()
            self.ball_opponent.x_pos = self.opponent_ball_pos["x"]
            self.ball_opponent.y_pos = self.opponent_ball_pos["y"]
            self.ball_opponent.draw()

            self.ball_player.update_pos(mouse_coords)
            self.ball_player.y_speed = self.ball_player.check_gravity()

            if self.ball_player.collides_with(self.basket) and not self.holding_ball:
                self.points += 1
                self.log("Points:", self.points)
                self.initialize_player_ball()  # Put player ball back to its starting position

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False

                if event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 1:
                        if self.ball_player.check_select(event.pos):
                            # active_select = True
                            self.holding_ball = True

                if event.type == pygame.MOUSEBUTTONUP:
                    if event.button == 1:
                        # active_select = False
                        self.holding_ball = False
                    self.ball_player.check_select((-1000, -1000))

            self.log("Client sends position to server")
            if IS_ENCRYPTION_ENABLED:
                self.is_in_encrypted_session = True
            self.send(
                {"x position": self.ball_player.x_pos, "y position": self.ball_player.y_pos, "points": self.points})

            pygame.display.flip()
            self.clock.tick(self.fps)

            if self.time_left_in_seconds <= 1:
                self.time_left_in_seconds = 0
                self.in_game = False
                break

        self.end_game()

    def end_game(self):
        while self.running:
            self.screen.fill(self.WHITE)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False

            font = pygame.font.SysFont("Arial", 30)
            self.draw_text(f"Player Points: {self.points}", font, self.BLACK, 10, 10)


            self.draw_text(f"Time left: {self.time_left_in_seconds}", font, self.BLACK, 200, 10)
            self.save_time_left_in_seconds = self.time_left_in_seconds
            self.draw_text(f"Opponent points: {self.opponent_points}", font, self.BLACK, 70, 40)
            self.draw_text(f"Player: {self.player}", font, self.BLACK, 350, 10)
            self.draw_text(f"Opponent: {self.opponent}", font, self.BLACK, 500, 10)
            # self.draw_text(self.situation, font, self.GREEN, 300, 150)
            if self.points > self.opponent_points:
                self.draw_text(f"You win!", font, self.GREEN, 300, 150)
            elif self.points < self.opponent_points:
                self.draw_text(f"You lost", font, self.RED, 300, 150)
            else:
                self.draw_text(f"It's a tie", font, self.BLACK, 300, 150)

            pygame.display.flip()
            self.clock.tick(self.fps)

    def init_session_with_server(self):
        if IS_ENCRYPTION_ENABLED:
            self.send({"username": self.player, "request public key": "yes"})

            dict_json_public_key_from_server = {}

            data_from_server = self.receive()
            try:
                dict_json_public_key_from_server = json.loads(data_from_server)
                self.log("dict_json_response_from_server=", dict_json_public_key_from_server)


            except ValueError:
                self.log("Failed to parse JSON response from server. Retrying...")

            if "public key as pem" not in dict_json_public_key_from_server:
                print("Error: Server didn't send public key")
                exit(1)

            public_key_pem_as_hex_string: str = dict_json_public_key_from_server["public key as pem"]
            public_key_pem_as_bytes: bytes = bytes.fromhex(public_key_pem_as_hex_string)

            self.public_key = self.rsa_encryptor.convert_public_key_pem_to_public_key(public_key_pem_as_bytes)

            encrypted_symmetric_key = self.rsa_encryptor.encrypt_using_public_key(
                self.public_key, self.encryption_symmetric_key
            )

            self.is_in_encrypted_session = False
            self.send({
                "encrypted symmetric key": encrypted_symmetric_key.hex(),
                "encryption nonce": self.encryption_nonce.hex()
            })
            self.is_in_encrypted_session = True

        else:
            self.is_in_encrypted_session = False
            self.send({"username": self.player})



    def start(self, player_name):

        self.player = player_name
        self.connect_to_server()

        if self.running:

            self.init_session_with_server()

            self.network_thread = threading.Thread(target=self.network_handler, daemon=True)
            self.network_thread.start()
            self.waiting_for_game()
            self.main_game_loop()

        self.client_socket.close()
        pygame.quit()


if __name__ == "__main__":
    player = input("Enter your player name: ")
    client = Client()
    client.start(player)
