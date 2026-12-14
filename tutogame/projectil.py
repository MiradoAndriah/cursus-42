try:
    import pygame
except ImportError:
    raise("importe pygame error")

class Projectil(pygame.sprite.Sprite):
    def __init__(self):
        super().__init__()
        self.speed = 2
        self.image = pygame.image.load('assets/projectile.png')
        self.rect = self.image.get_rect()