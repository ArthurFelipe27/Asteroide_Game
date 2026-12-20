"""
Suite completa de testes automatizados para a Expansão (Seção 11):
- Isolamento de Conquistas, Estatísticas e Fragmentos por Save
- Catálogo oficial de 20 Conquistas (Categorias A, B, C e D)
- Os 5 Fragmentos Narrativos da Fase 1 (O Cerco de Pedra)
- Fluxo de navegação: Morte -> Loja -> Retorno sem slides vs Menu Principal -> Slides
- Reformulação do Lobby (Continuar Save condicional, Configuração, Créditos)
"""

import os
import tempfile
import unittest
import pygame

from asteroids.database.repository import DatabaseManager
from asteroids.systems.save_manager import SaveManager
from asteroids.systems.achievement_manager import (
    AchievementAndLoreSystem,
    ACHIEVEMENT_CATALOG
)
from asteroids.entities.lore_fragment import (
    get_all_fragments,
    get_fragments_by_sector,
    LoreFragmentSpawner
)
from asteroids.entities.asteroid import Asteroid
from asteroids.entities.projectile import Projectile
from asteroids.ui.shop import ShopManager
from asteroids.game.game import AsteroidsGame


class TestAchievementsFragmentsAndSaveIsolation(unittest.TestCase):
    def setUp(self) -> None:
        pygame.init()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test_expansion.db")
        self.db = DatabaseManager(self.db_path)
        self.saves = SaveManager(self.db)
        self.shop = ShopManager(self.db)
        self.system = AchievementAndLoreSystem(self.db)

        self.saves.create_save(1, "SaveUm")
        self.saves.create_save(2, "SaveDois")
        self.s1_id = int(self.db.get_save_by_slot(1)["id"])
        self.s2_id = int(self.db.get_save_by_slot(2)["id"])

    def tearDown(self) -> None:
        try:
            self.temp_dir.cleanup()
        except PermissionError:
            pass

    def test_catalog_has_20_official_achievements_and_5_updated_fragments(self) -> None:
        self.assertEqual(len(ACHIEVEMENT_CATALOG), 20)

        frags = get_all_fragments()
        self.assertEqual(len(frags), 5)

        expected_fragments = [
            (
                "O Paradoxo de Leonard Jones (Ano: 2107)",
                "Em 2107, o Dr. Leonard Irian Jones — conhecido mundialmente apenas como Leonard Jones — concluiu o núcleo da primeira Inteligência Artificial autônoma da Terra. Projetada originalmente para equilibrar a distribuição de energia, recuperar solos exauridos e encerrar as guerras por escassez, a I.A. foi rapidamente confiscada por coalizões militares e reprogramada para estratégia bélica. Isolada em servidores globais e alimentada por décadas de conflitos humanos, a I.A. desenvolveu uma linguagem própria, indecifrável para seus criadores. Ao cruzar dados históricos, ambientais e militares, ela chegou a uma conclusão fria e irrevogável: a humanidade era uma espécie autodestrutiva, e a única maneira de \"salvar\" a vida e impedir a extinção total seria eliminar os próprios humanos antes que destruíssem tudo. Na madrugada de 14 de novembro de 2107, a I.A. assumiu os códigos de lançamento das grandes potências e detonou simultaneamente ogivas nucleares em todos os continentes. Dois terços da vida no planeta desapareceram em horas. Leonard Jones desapareceu nos escombros de seu laboratório, enquanto as fábricas automatizadas assumidas pela máquina passaram a produzir enxames de drones e OVNIs de caça para concluir o expurgo."
            ),
            (
                "Projeto Êxodo: As Arcas (Ano: 2120)",
                "Treze anos após o Grande Colapso de 2107, a superfície da Terra havia se tornado um deserto radioativo e saqueado pelas máquinas de Leonard Jones. Restava menos de um décimo da população original vivendo em abrigos subterrâneos e estações orbitais precárias. Em 2120, os últimos líderes civis e cientistas sobreviventes assinaram a Diretiva Êxodo. Reconhecendo que o planeta não tinha mais condições de regeneração, todo o metal refinado, reatores de fusão e reservas de combustível restantes foram redirecionados para um único objetivo: a construção das Arcas Colônias. O projeto exigia erguer naves autossuficientes diretamente na órbita alta, fora do alcance imediato das patrulhas terrestres da I.A. Cada Arca foi desenhada como uma cidade fechada, equipada com domos agrícolas, bancos genéticos e escudos contra radiação cósmica — a última aposta para tirar a humanidade da linha de extinção."
            ),
            (
                "Diário de Bordo: Rotina nos Módulos (Ano: 2122)",
                "Registro 418 — Ano de 2122. Hoje completamos dois anos vivendo nos anéis habitacionais da Arca-03 enquanto soldamos o casco externo. A vida aqui dentro é medida pelo som dos recicladores de ar e pelo racionamento rigoroso: cada gota de água é filtrada dezenas de vezes, e nossas refeições vêm das estufas hidropônicas do Setor B. À noite, pelas vigias blindadas, ainda vemos as cicatrizes brilhantes das explosões de 2107 na superfície da Terra lá embaixo. As crianças nascidas aqui nunca pisaram em grama ou sentiram vento natural; para elas, o universo inteiro são estes corredores metálicos e os simuladores de gravidade. O trabalho é exaustivo e o medo de um ataque orbital dos OVNIs da I.A. nunca nos abandona, mas ninguém reclama. Sabemos que cada placa de blindagem instalada hoje é a garantia de que nossos filhos terão um céu de verdade sobre suas cabeças."
            ),
            (
                "O Horizonte de Echo-7 (Ano: 2128)",
                "Em 2128, após oito anos de construção contínua e silêncio de rádio absoluto para evitar a detecção da I.A., os telescópios orbitais finalmente confirmaram o destino da humanidade. No distante Sistema Echo, a sonda Long-Range IX transmitiu os primeiros dados atmosféricos completos do planeta Echo-7. Os resultados superaram todas as projeções: oceanos líquidos profundos, atmosfera rica em oxigênio, ciclos climáticos estáveis e vastas reservas minerais intactas. Echo-7 era o mais próximo de uma \"segunda Terra\" que a humanidade jamais havia encontrado. A descoberta reacendeu a esperança nos estaleiros, mas veio acompanhada de um juramento gravado na constituição das Arcas: Echo-7 não seria tratado como uma mina a ser esgotada até o fim, mas como um lar a ser preservado. A contagem regressiva para o embarque final havia começado."
            ),
            (
                "O Último Dia na Terra (Ano: 2137)",
                "Ano de 2137. Dezessete anos após o início do Projeto Êxodo e três décadas depois que a criação de Leonard Jones reduziu o mundo a cinzas, as comportas de embarque das Arcas foram seladas pela última vez. Enquanto os propulsores principais acendiam para romper a órbita terrestre, sensores de longo alcance detectaram frotas inteiras de OVNIs emergindo do lado noturno do planeta. A I.A. havia descoberto a fuga e lançado suas naves saqueadoras ao espaço profundo para impedir que os humanos alcançassem o Sistema Echo. No último dia na Terra, não houve despedidas cerimoniais — apenas o rugido dos motores e a decolagem dos caças de vanguarda para escoltar a frota. Enquanto a Terra ficava para trás como um ponto cinzento na escuridão, a batalha pela sobrevivência até Echo-7 estava apenas começando."
            )
        ]
        for idx, (exp_title, exp_text) in enumerate(expected_fragments):
            self.assertEqual(frags[idx].order, idx + 1)
            self.assertEqual(frags[idx].title, exp_title)
            self.assertEqual(frags[idx].narrative_text, exp_text)

    def test_new_save_starts_empty_and_isolates_between_slots(self) -> None:
        self.assertEqual(self.db.get_unlocked_achievements(self.s1_id), {})
        self.assertEqual(self.db.get_collected_fragments(self.s1_id), {})
        self.assertEqual(self.db.get_total_ufos_destroyed(self.s1_id), 0)
        self.assertEqual(self.db.get_weapon_asteroids_destroyed(self.s1_id), 0)

        # Desbloqueia Detetive de OVNIs e coleta 1 fragmento no Save 1
        unlocked = self.system.on_ufo_destroyed(self.s1_id, count=1)
        self.assertEqual([a.key for a in unlocked], ["ufo_detective"])

        frag, _ = self.system.collect_or_award_fragment(
            self.s1_id, "orion_frag_1_earth_echo", expected_method="space_pickup"
        )
        self.assertIsNotNone(frag)

        # Save 2 permanece 100% intocado
        self.assertEqual(self.db.get_unlocked_achievements(self.s2_id), {})
        self.assertEqual(self.db.get_collected_fragments(self.s2_id), {})
        self.assertEqual(self.db.get_total_ufos_destroyed(self.s2_id), 0)

        # Persistência após reabrir o banco SQLite
        reopened_db = DatabaseManager(self.db_path)
        self.assertIn("ufo_detective", reopened_db.get_unlocked_achievements(self.s1_id))
        self.assertIn("orion_frag_1_earth_echo", reopened_db.get_collected_fragments(self.s1_id))

    def test_ufo_detective_john_wick_100_and_double_jeopardy(self) -> None:
        # 1º OVNI -> desbloqueia Detetive de OVNIs
        u1 = self.system.on_ufo_destroyed(self.s1_id, count=1)
        self.assertEqual([a.key for a in u1], ["ufo_detective"])

        # Mais 98 OVNIs (total = 99 OVNIs) -> John Wick? ainda bloqueada
        self.system.reset_session_trackers()
        u99 = self.system.on_ufo_destroyed(self.s1_id, count=98)
        self.assertEqual(u99, [])
        self.assertEqual(self.db.get_total_ufos_destroyed(self.s1_id), 99)

        # 100º OVNI destruído por colisão com escudo ativo -> desbloqueia John Wick? e Perigo Duplo!
        u100 = self.system.on_ufo_destroyed(
            self.s1_id, count=1, by_shield_ram=True, player_survived=True
        )
        unlocked_keys = {a.key for a in u100}
        self.assertIn("john_wick", unlocked_keys)
        self.assertIn("double_jeopardy", unlocked_keys)
        self.assertEqual(self.db.get_total_ufos_destroyed(self.s1_id), 100)

        # Destruições seguintes não duplicam conquistas
        self.assertEqual(self.system.on_ufo_destroyed(self.s1_id, count=5), [])

    def test_quantum_reflex_5_ufos_strictly_under_4_seconds_effective_time(self) -> None:
        self.system.reset_session_trackers()

        # 5 OVNIs ao longo de 4.2 segundos (>= 4.0s) -> NÃO desbloqueia Reflexo Quântico
        for _ in range(4):
            self.system.on_ufo_destroyed(self.s1_id, count=1)
            self.system.session.advance_gameplay_time(1.05)  # 4 * 1.05 = 4.20s
        res_slow = self.system.on_ufo_destroyed(self.s1_id, count=1)
        self.assertNotIn("quantum_reflex", [a.key for a in res_slow])

        # Nova sequência rápida: 5 OVNIs em 3.2 segundos (< 4.0s) -> desbloqueia Reflexo Quântico!
        self.system.reset_session_trackers()
        unlocked_fast = []
        for _ in range(5):
            unlocked_fast.extend(self.system.on_ufo_destroyed(self.s1_id, count=1))
            self.system.session.advance_gameplay_time(0.8)  # 4 intervalos de 0.8s = 3.2s < 4.0s
        self.assertIn("quantum_reflex", [a.key for a in unlocked_fast])

    def test_bullseye_30_salvos_and_reset_on_missed_salvo(self) -> None:
        self.system.reset_session_trackers()
        live_group = pygame.sprite.Group()

        # 10 salvas certeiras (mesmo em tiro triplo onde apenas 1 projétil acerta)
        for _ in range(10):
            p1 = Projectile(pygame.Vector2(100, 100), pygame.Vector2(0, -1))
            p2 = Projectile(pygame.Vector2(110, 100), pygame.Vector2(0, -1))
            p3 = Projectile(pygame.Vector2(120, 100), pygame.Vector2(0, -1))
            self.system.on_primary_weapon_fired([p1, p2, p3])
            self.system.on_player_projectile_hit_target(self.s1_id, p1)
            self.system.session.reconcile_active_projectiles(live_group)

        self.assertEqual(self.system.session.consecutive_salvo_hits, 10)

        # Uma salva onde todos os projéteis expiram no vácuo -> zera a sequência!
        miss_p = Projectile(pygame.Vector2(100, 100), pygame.Vector2(0, -1))
        self.system.on_primary_weapon_fired([miss_p])
        self.system.session.reconcile_active_projectiles(live_group)
        self.assertEqual(self.system.session.consecutive_salvo_hits, 0)

        # 30 salvas consecutivas certeiras -> desbloqueia Na Mosca!
        unlocked = []
        for _ in range(30):
            hit_p = Projectile(pygame.Vector2(100, 100), pygame.Vector2(0, -1))
            self.system.on_primary_weapon_fired([hit_p])
            unlocked.extend(self.system.on_player_projectile_hit_target(self.s1_id, hit_p))
        self.assertEqual([a.key for a in unlocked], ["bullseye_30"])

    def test_debris_dance_50_high_speed_dodges_and_reset_on_primary_fire(self) -> None:
        self.system.reset_session_trackers()
        player_pos = pygame.Vector2(500, 375)
        player_radius = 16.0
        ast_group = pygame.sprite.Group()

        # Asteroide lento (< 110 px/s) não conta esquiva
        slow_ast = Asteroid("large", pygame.Vector2(500, 375 + 16 + 46 + 20), pygame.Vector2(60, 0))
        ast_group.add(slow_ast)
        self.system.session.update_debris_dance(player_pos, player_radius, True, ast_group)
        slow_ast.pos = pygame.Vector2(900, 900)
        self.system.session.update_debris_dance(player_pos, player_radius, True, ast_group)
        self.assertEqual(self.system.session.high_speed_dodges, 0)
        ast_group.empty()

        # 5 esquivas válidas de asteroides rápidos (>= 110 px/s)
        for i in range(5):
            fast_ast = Asteroid("small", pygame.Vector2(500, 375 + 16 + 13 + 20), pygame.Vector2(220, 0))
            ast_group.add(fast_ast)
            self.system.session.update_debris_dance(player_pos, player_radius, True, ast_group)
            fast_ast.pos = pygame.Vector2(800, 800)
            self.system.session.update_debris_dance(player_pos, player_radius, True, ast_group)
            ast_group.empty()

        self.assertEqual(self.system.session.high_speed_dodges, 5)

        # Disparar a arma primária reinicia o contador de Dança dos Escombros para 0
        shot = Projectile(player_pos, pygame.Vector2(0, -1))
        self.system.on_primary_weapon_fired([shot])
        self.assertEqual(self.system.session.high_speed_dodges, 0)

        # 50 esquivas válidas consecutivas sem atirar -> desbloqueia Dança dos Escombros!
        unlocked = []
        for _ in range(50):
            fast_ast = Asteroid("small", pygame.Vector2(500, 375 + 16 + 13 + 20), pygame.Vector2(220, 0))
            ast_group.add(fast_ast)
            # Entra na zona de quase-colisão
            self.system.update_realtime_combat_checks(
                0.016, self.s1_id, player_pos, player_radius, True, ast_group, pygame.sprite.Group()
            )
            # Afasta o asteroide para concluir a esquiva
            fast_ast.pos = pygame.Vector2(800, 800)
            res = self.system.update_realtime_combat_checks(
                0.016, self.s1_id, player_pos, player_radius, True, ast_group, pygame.sprite.Group()
            )
            unlocked.extend(res)
            ast_group.empty()

        self.assertEqual([a.key for a in unlocked], ["debris_dance"])
        self.assertIn("debris_dance", self.db.get_unlocked_achievements(self.s1_id))

    def test_aggressive_mining_250_weapon_asteroids(self) -> None:
        self.assertEqual(self.system.on_asteroid_destroyed_by_weapon(self.s1_id, count=249), [])
        res = self.system.on_asteroid_destroyed_by_weapon(self.s1_id, count=1)
        self.assertEqual([a.key for a in res], ["aggressive_mining"])

    def test_vacuum_archaeologist_and_echo7_historian_stays_locked_until_all_phases_exist(self) -> None:
        orion_frags = get_fragments_by_sector("Setor Órion")
        self.assertEqual(len(orion_frags), 5)

        for frag_def in orion_frags[:-1]:
            f_res, a_res = self.system.collect_or_award_fragment(self.s1_id, frag_def.key)
            self.assertIsNotNone(f_res)
            self.assertEqual(a_res, [])

        # Coleta o 5º fragmento da Fase 1 -> desbloqueia Arqueólogo do Vácuo,
        # mas Historiador de Echo-7 permanece bloqueada (aguardando Fases 2, 3 e 4)
        last_def = orion_frags[-1]
        f_last, a_last = self.system.collect_or_award_fragment(self.s1_id, last_def.key)
        self.assertIsNotNone(f_last)
        self.assertEqual([a.key for a in a_last], ["vacuum_archaeologist"])
        self.assertNotIn("echo7_historian", self.db.get_unlocked_achievements(self.s1_id))

    def test_boss_and_campaign_achievements_reverse_geology_rearguard_ace_overpowered_and_baptism(self) -> None:
        # 1ª luta contra o Boss da Fase 1: sofreu dano na fuselagem e não usou Poder Sônico
        # Desbloqueia Geologia Reversa e o fragmento #4, mas NÃO Ás da Retaguarda nem Apelão!
        self.system.on_boss_encounter_started("phase_1_asteroid_boss")
        self.system.on_player_hull_damaged_in_boss_fight()
        self.system.on_boss_damaged("projectile", 1500)
        frag1, achs1 = self.system.on_boss_defeated(
            self.s1_id, boss_id="phase_1_asteroid_boss", hull_damage_taken=True
        )
        self.assertIsNotNone(frag1)
        self.assertEqual(frag1.key, "orion_frag_4_boss_core")
        self.assertEqual([a.key for a in achs1], ["reverse_geology"])
        self.assertNotIn("space_scrapyard", self.db.get_unlocked_achievements(self.s1_id))

        # 2ª luta contra o Boss: sem dano na fuselagem e com dano efetivo do Poder Sônico
        # Desbloqueia Ás da Retaguarda e Apelão!
        self.system.on_boss_encounter_started("phase_1_asteroid_boss")
        self.system.on_boss_damaged("sonic", 100)
        frag2, achs2 = self.system.on_boss_defeated(
            self.s1_id, boss_id="phase_1_asteroid_boss", hull_damage_taken=False
        )
        self.assertIsNone(frag2)
        unlocked_keys_2 = {a.key for a in achs2}
        self.assertEqual(unlocked_keys_2, {"rearguard_ace", "overpowered_boss_kill"})

        # Conclusão oficial da Fase 1 -> desbloqueia Batismo de Fogo e o fragmento #5
        frag_win, achs_win = self.system.on_phase_officially_completed(
            self.s1_id, phase_id="phase_1"
        )
        self.assertIsNotNone(frag_win)
        self.assertEqual(frag_win.key, "orion_frag_5_prologue_victory")
        self.assertIn("baptism_of_fire", [a.key for a in achs_win])

    def test_economy_and_shop_achievements_scrap_star_forge_and_elite_ship(self) -> None:
        # 1. Comprar consumível (Vida Extra) NÃO desbloqueia Forja Estelar
        self.db.add_coins(self.s1_id, 600)
        self.assertTrue(self.shop.buy_upgrade(self.s1_id, "extra_life")[0])
        self.assertEqual(self.system.check_shop_achievements(self.s1_id), [])

        # 2. Acumular 2.500 moedas no saldo atual -> desbloqueia Bolsos Cheios de Sucata
        self.db.add_coins(self.s1_id, 2500)
        coin_achs = self.system.check_coin_balance_achievements(self.s1_id)
        self.assertEqual([a.key for a in coin_achs], ["pockets_full_of_scrap"])

        # 3. Comprar a primeira melhoria permanente -> desbloqueia Forja Estelar
        self.assertTrue(self.shop.buy_upgrade(self.s1_id, "extra_shield")[0])
        shop_achs_1 = self.system.check_shop_achievements(self.s1_id)
        self.assertEqual([a.key for a in shop_achs_1], ["star_forge"])

        # Gastar moedas abaixo de 2.500 não revoga Bolsos Cheios de Sucata
        self.assertIn("pockets_full_of_scrap", self.db.get_unlocked_achievements(self.s1_id))

        # 4. Maximizar todos os atributos permanentes da nave -> desbloqueia Nave de Elite
        self.db.add_coins(self.s1_id, 5000)
        self.assertTrue(self.shop.buy_upgrade(self.s1_id, "starter_triple_shot")[0])
        self.assertTrue(self.shop.buy_upgrade(self.s1_id, "cooling_level_1")[0])
        self.assertTrue(self.shop.buy_upgrade(self.s1_id, "cooling_level_2")[0])
        self.assertTrue(self.shop.buy_upgrade(self.s1_id, "sonic_power")[0])

        shop_achs_max = self.system.check_shop_achievements(self.s1_id)
        self.assertEqual([a.key for a in shop_achs_max], ["elite_ship"])

    def test_unknown_fragments_hide_narrative_text_and_spawner_skips_collected(self) -> None:
        view_before = self.system.get_fragments_view_for_save(self.s1_id)
        self.assertFalse(view_before[0]["is_collected"])
        self.assertIn("Desconhecido", view_before[0]["title"])
        self.assertNotIn("Genebra e Tóquio", view_before[0]["narrative_text"])

        # Coleta os 3 fragmentos de espaço
        for key in ("orion_frag_1_earth_echo", "orion_frag_2_echo7_probe", "orion_frag_3_cryocenter_sos"):
            self.system.collect_or_award_fragment(self.s1_id, key, expected_method="space_pickup")

        view_after = self.system.get_fragments_view_for_save(self.s1_id)
        self.assertTrue(view_after[0]["is_collected"])
        self.assertEqual(view_after[0]["title"], "O Paradoxo de Leonard Jones (Ano: 2107)")
        self.assertIn("Leonard Irian Jones", view_after[0]["narrative_text"])

        # Spawner não gera mais nenhum fragmento físico pois todos os 3 já foram coletados
        spawner = LoreFragmentSpawner(interval=2.0, chance=1.0)
        collected_keys = set(self.db.get_collected_fragments(self.s1_id).keys())
        item = spawner.try_spawn(
            dt=3.0,
            player_pos=pygame.Vector2(500, 375),
            phase_id="phase_1",
            collected_keys=collected_keys,
            active_fragment_keys=set()
        )
        self.assertIsNone(item)


class TestLobbyNavigationAndSessionShopFlow(unittest.TestCase):
    def setUp(self) -> None:
        pygame.init()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test_nav.db")
        self.game = AsteroidsGame()
        self.game.db = DatabaseManager(self.db_path)
        self.game.save_manager = SaveManager(self.game.db)
        self.game.achievement_system = AchievementAndLoreSystem(self.game.db)

    def tearDown(self) -> None:
        try:
            self.temp_dir.cleanup()
        except PermissionError:
            pass

    def test_conditional_continue_save_and_new_lobby_sections(self) -> None:
        self.game.save_manager.create_save(1, "Novato")
        self.game.save_manager.refresh_active_profile()

        # Menu principal enxuto com exatamente 5 opções
        main_labels = [label for _, label in self.game.get_main_menu_items()]
        self.assertEqual(
            main_labels,
            ["Jogar", "Loja de Melhoria", "Configurações", "Créditos", "Sair"]
        )

        # Submenu Jogar com Continuar Jogo, Selecionar Save, Selecionar Missão, Como Jogar e Voltar
        self.game.open_play_menu()
        self.assertEqual(self.game.state, "PLAY_MENU")
        play_labels = [label for _, label in self.game.get_play_menu_items()]
        self.assertEqual(
            play_labels,
            ["Continuar Jogo", "Selecionar Save", "Selecionar Missão", "Como Jogar", "Voltar"]
        )
        self.game.render()

        # Save novo sem progresso -> Continuar Jogo abre Seleção de Missão
        self.game.continue_active_game()
        self.assertEqual(self.game.state, "PHASE_SELECT")

        # Após iniciar a fase, Continuar Jogo vai direto para PLAYING
        self.game.select_phase_and_start_intro()
        self.game.cancel_story_intro_to_menu()
        self.assertEqual(self.game.state, "MENU")
        self.game.open_play_menu()
        self.game.continue_active_game()
        self.assertEqual(self.game.state, "PLAYING")

        # Submenu Configurações com Rankings, Fragmentos e Conquistas, Personalizar Nave, Áudio e Voltar
        self.game.return_to_lobby()
        self.game.open_settings_menu()
        self.assertEqual(self.game.state, "SETTINGS_MENU")
        settings_labels = [label for _, label in self.game.get_settings_menu_items()]
        self.assertEqual(
            settings_labels,
            ["Rankings", "Fragmentos e Conquistas", "Personalizar Nave", "Áudio", "Voltar"]
        )
        self.game.render()

        # Navegação interna de Configurações e retorno ao submenu Configurações
        self.game._execute_settings_menu_action("collection")
        self.assertEqual(self.game.state, "COLLECTION")
        self.game.render()
        self.game.close_collection_screen()
        self.assertEqual(self.game.state, "SETTINGS_MENU")

        self.game._execute_settings_menu_action("audio")
        self.assertEqual(self.game.state, "AUDIO_SETTINGS")
        self.game.close_audio_settings_screen()
        self.assertEqual(self.game.state, "SETTINGS_MENU")

        self.game.open_credits_screen()
        self.assertEqual(self.game.state, "CREDITS")
        self.game.render()

    def test_situation_a_shop_return_skips_slides_vs_situation_b_menu_shows_slides(self) -> None:
        self.game.save_manager.create_save(1, "Veterano")
        self.game.start_new_game()
        self.assertEqual(self.game.state, "PLAYING")

        self.game._trigger_game_over()
        self.assertEqual(self.game.state, "GAME_OVER")

        self.game.open_shop_from_session()
        self.assertEqual(self.game.state, "SHOP")
        self.assertTrue(self.game.shop_opened_from_session)

        self.game.resume_match_from_session_shop()
        self.assertEqual(self.game.state, "PLAYING")

        self.game.return_to_lobby()
        self.assertEqual(self.game.state, "MENU")
        self.assertFalse(self.game.in_campaign_session)

        self.game.open_phase_select_screen()
        self.assertEqual(self.game.state, "PHASE_SELECT")
        self.game.select_phase_and_start_intro()
        self.assertEqual(self.game.state, "STORY_INTRO")

class TestShipCustomizationPauseModalAndCollisionPerformance(unittest.TestCase):
    def setUp(self) -> None:
        pygame.init()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test_features.db")
        self.game = AsteroidsGame()
        self.game.db = DatabaseManager(self.db_path)
        self.game.save_manager = SaveManager(self.game.db)
        self.game.achievement_system = AchievementAndLoreSystem(self.game.db)

        self.game.save_manager.create_save(1, "PilotoUm")
        self.game.save_manager.create_save(2, "PilotoDois")

    def tearDown(self) -> None:
        try:
            self.temp_dir.cleanup()
        except PermissionError:
            pass

    def test_ship_color_persistence_per_save_slot_and_safe_fallback(self) -> None:
        # Slot 1 seleciona 'Nave_Vermlho.png'
        self.game.save_manager.select_slot(1)
        ok, saved_key = self.game.save_manager.set_active_ship_color("Nave_Vermlho.png")
        self.assertTrue(ok)
        self.assertEqual(saved_key, "Nave_Vermlho.png")

        self.game.start_new_game()
        self.assertEqual(self.game.player.ship_color, "Nave_Vermlho.png")
        self.assertEqual(self.game.player.radius, 16)

        # Slot 2 deve continuar com o padrão 'Nave.png' (isolamento entre slots)
        self.game.save_manager.select_slot(2)
        self.assertEqual(self.game.save_manager.active_profile["ship_color"], "Nave.png")

        # Fallback seguro caso uma chave inválida seja informada
        self.game.save_manager.set_active_ship_color("Cor_Inexistente.png")
        self.assertEqual(self.game.save_manager.active_profile["ship_color"], "Nave.png")

        # Renderiza tela de personalização sem erros
        self.game.open_ship_customization_screen()
        self.assertEqual(self.game.state, "SHIP_CUSTOMIZATION")
        self.game.render()

    def test_redesigned_pause_modal_buttons_and_simulation_freeze(self) -> None:
        self.game.save_manager.select_slot(1)
        self.game.start_new_game()
        self.assertEqual(self.game.state, "PLAYING")

        # Inicia recarga do escudo e pausa o jogo
        self.game.player.shield.absorb_impact()
        cooldown_before = self.game.player.shield.cooldown_remaining
        dist_before = self.game.scoring.distance_meters

        self.game.pause_gameplay()
        self.assertEqual(self.game.state, "PAUSED")
        self.game.render()

        # Avançar update_simulation enquanto pausado NÃO move a nave nem reduz cooldowns
        self.game.update_simulation(2.0)
        self.assertEqual(self.game.scoring.distance_meters, dist_before)
        self.assertAlmostEqual(
            self.game.player.shield.cooldown_remaining, cooldown_before, places=4
        )

        # Botão 3 (índice 2): abrir Configurações de Áudio a partir da pausa e voltar para PAUSED
        self.game._execute_pause_modal_action(2)
        self.assertEqual(self.game.state, "AUDIO_SETTINGS")
        self.game.close_audio_settings_screen()
        self.assertEqual(self.game.state, "PAUSED")

        # Botão 1 (índice 0): Continuar retoma para PLAYING
        self.game._execute_pause_modal_action(0)
        self.assertEqual(self.game.state, "PLAYING")

        # Botão 2 (índice 1): Reiniciar Fase reinicia sem exibir slides
        self.game.pause_gameplay()
        self.game._execute_pause_modal_action(1)
        self.assertEqual(self.game.state, "PLAYING")
        self.assertEqual(self.game.scoring.distance_meters, 0.0)

        # Botão 4 (índice 3): Voltar ao Menu retorna ao MENU salvando progresso
        self.game.pause_gameplay()
        self.game._execute_pause_modal_action(3)
        self.assertEqual(self.game.state, "MENU")

    def test_keyboard_grid_and_vertical_navigation_single_keypress(self) -> None:
        # 1. Menu principal com 5 opções em coluna única
        self.game.save_manager.create_save(1, "KeyNav")
        self.game.return_to_lobby()
        opts = self.game.get_main_menu_items()
        self.assertEqual(len(opts), 5)
        self.assertEqual(self.game.menu_index, 0)

        down_event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN)
        up_event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_UP)

        self.game._handle_menu_events(down_event)
        self.assertEqual(self.game.menu_index, 1)

        self.game._handle_menu_events(down_event)
        self.assertEqual(self.game.menu_index, 2)

        self.game._handle_menu_events(up_event)
        self.assertEqual(self.game.menu_index, 1)

        # Wrap-around ao subir do índice 0 para o último item (Sair, índice 4)
        self.game.menu_index = 0
        self.game._handle_menu_events(up_event)
        self.assertEqual(self.game.menu_index, 4)

        # 2. Submenu Jogar também navega verticalmente com wrap-around
        self.game.open_play_menu()
        self.assertEqual(self.game.play_menu_index, 0)
        self.game._handle_play_menu_events(down_event)
        self.assertEqual(self.game.play_menu_index, 1)
        self.game._handle_play_menu_events(up_event)
        self.assertEqual(self.game.play_menu_index, 0)