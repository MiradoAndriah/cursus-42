try:
    import pygame
except ImportError:
    raise("importe pygame error")

from player import Player
from monster import Monster


#class representer le jeux
class Game:
    def __init__(self):
        self.all_players = pygame.sprite.Group()
        self.player = Player(self)
        self.all_players.add(self.player)
        self.all_monster = pygame.sprite.Group()
        self.pressed = {}
        self.spawn_monster()

    def check_collision(self, sprite, group):
        return pygame.sprite.spritecollide(sprite, group, False, pygame.sprite.collide_mask)
    
    def spawn_monster(self):
         monster= Monster(self)
         self.all_monster.add(monster)