import pygame

class Ball:
    def __init__(self, pygame_screen, screen_height, screen_width,
                    mouse_trajectory, wall_thickness,
                    x_pos, y_pos, radius, color,  retention, y_speed, x_speed,  friction):
        self.BOUNCE_STOP = 0.3
        self.GRAVITY = 0.5
        self.wall_thickness = wall_thickness
        self.screen = pygame_screen
        self.screen_height = screen_height
        self.screen_width = screen_width
        self.mouse_trajectory = mouse_trajectory
        self.x_pos = x_pos
        self.y_pos = y_pos
        self.radius = radius
        self.color = color
        self.retention = retention
        self.y_speed = y_speed
        self.x_speed = x_speed

        self.circle = ''
        self.selected = False
        self.friction = friction
        self.x_push = 0
        self.y_push = 0


    def draw(self):
        self.circle = pygame.draw.circle(self.screen, self.color, (self.x_pos, self.y_pos), self.radius)

    def rect(self):
        x = self.x_pos - self.radius
        y = self.y_pos - self.radius
        width = self.radius * 2
        height = self.radius * 2
        return pygame.Rect(x, y, width, height)

    def collides_with(self, other):
        if self.rect().colliderect(other.rect()):
            return True
        return False

    def check_gravity(self):
        if not self.selected:
            if self.y_pos < self.screen_height - self.radius - (self.wall_thickness / 2): #if in the air aply gravity
                self.y_speed += self.GRAVITY
            else: #if the ball hits the ground checks how much bounce if any
                if self.y_speed > self.BOUNCE_STOP:
                    self.y_speed = self.y_speed * -1 * self.retention
                else:
                    if abs(self.y_speed) <= self.BOUNCE_STOP:
                        self.y_speed = 0
            if (self.x_pos < self.radius + (self.wall_thickness/2) and self.x_speed < 0) or \
                    (self.x_pos > self.screen_width - self.radius - (self.wall_thickness/2) and self.x_speed > 0): #If the ball hits the left or right wall while moving toward it, reverse and dampen its horizontal speed.
                self.x_speed *= -1 * self.retention
                if abs(self.x_speed) < self.BOUNCE_STOP: #if speed to small stop the ball
                    self.x_speed = 0
            if self.y_speed == 0 and self.x_speed != 0: #aply friction
                if self.x_speed > 0:
                    self.x_speed -= self.friction
                elif self.x_speed < 0:
                    self.x_speed += self.friction
        else:
            self.x_speed = self.x_push
            self.y_speed = self.y_push

            # Clamp x position to stay within walls
            if self.x_pos < self.radius + self.wall_thickness / 2:
                self.x_pos = self.radius + self.wall_thickness / 2
            elif self.x_pos > self.screen_width - self.radius - self.wall_thickness / 2:
                self.x_pos = self.screen_width - self.radius - self.wall_thickness / 2

    # Clamp y position to stay within ceiling and floor
            if self.y_pos < self.radius + self.wall_thickness / 2:
                self.y_pos = self.radius + self.wall_thickness / 2
            elif self.y_pos > self.screen_height - self.radius - self.wall_thickness / 2:
                self.y_pos = self.screen_height - self.radius - self.wall_thickness / 2

        return self.y_speed

    def calc_motion_vector(self):
        x_speed = 0
        y_speed = 0
        if len(self.mouse_trajectory) > 10:
            x_speed = (self.mouse_trajectory[-1][0] - self.mouse_trajectory[0][0]) / len(self.mouse_trajectory)
            y_speed = (self.mouse_trajectory[-1][1] - self.mouse_trajectory[0][1]) / len(self.mouse_trajectory)
        return x_speed, y_speed


    def update_pos(self, mouse):
        if not self.selected:
            self.y_pos += self.y_speed
            self.x_pos += self.x_speed
        else:
            self.x_pos = mouse[0]
            self.y_pos = mouse[1]

    def check_select(self, pos):
        self.selected = False
        if self.circle.collidepoint(pos):
            self.selected = True
        return self.selected
