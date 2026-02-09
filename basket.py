import pygame

class Basket:
    def __init__(self, x, y, color):
        self.x = x
        self.y = y
        self.color = color
        self.width = 100
        self.height = 50

    def draw(self, screen):
        pygame.draw.rect(screen, self.color, (self.x, self.y, self.width, self.height))

    def rect(self):
        x = self.x
        y = self.y
        width = self.width
        height = self.height
        return pygame.Rect(x, y, width, height)
