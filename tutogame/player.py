try:
    import pygame
except ImportError:
    raise("importe pygame error")
from projectil import Projectil

#class pour joueur
class Player(pygame.sprite.Sprite):
    def __init__(self, game):
        super().__init__()
        self.game = game
        self.health = 100
        self.max_health = 100
        self.attack = 10
        self.deplacevitesse = 5
        """regouper le project pour le lancer plusieur fois"""
        self.projectil = pygame.sprite.Group()
        self.image = pygame.image.load('assets/player.png')
        
        """recupere le rectangle de l image pour le pouvoir deplacer"""
        self.rect = self.image.get_rect()
        self.rect.x = 400
        self.rect.y = 500

    def mouv_rigth(self):
        if not self.game.check_collision(self, self.game.all_monster):
            self.rect.x += self.deplacevitesse

    def mouv_left(self):
        self.rect.x -= self.deplacevitesse

    def launch_projectil(self):
        #lance de la projectil plusieur fois(ajouter dans group)
        self.projectil.add(Projectil(self))