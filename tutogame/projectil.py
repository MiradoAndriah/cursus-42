try:
    import pygame
except ImportError:
    raise("importe pygame error")

class Projectil(pygame.sprite.Sprite):
    def __init__(self, player):
        super().__init__()
        self.player = player
        self.speed = 1
        self.image = pygame.image.load('assets/projectile.png')
        """redimensionner une image"""
        self.image = pygame.transform.scale(self.image,(50, 50))
        self.rect = self.image.get_rect()
        self.rect.x = player.rect.x + 120
        self.rect.y = player.rect.y + 80
        self.origine_image = self.image
        self.angle = 0

    def rotate(self):
        self.angle += 10
        self.image = pygame.transform.rotozoom(self.origine_image, self.angle, 1)

    def remove(self):
        self.player.projectil.remove(self)

    def move(self):
        self.rect.x += self.speed
        self.rotate()
        if not self.player.game.check_collision(self, self.player.game.all_monster):
            self.remove()

        if self.rect.x > 1080:
            self.remove()