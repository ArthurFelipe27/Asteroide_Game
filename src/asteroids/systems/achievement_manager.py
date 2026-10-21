"""
Módulo central de Conquistas e Recompensas Narrativas (achievement_manager.py).
Desacoplado da renderização visual, operando diretamente sobre o save_id ativo
no repositório SQLite e gerenciando tanto o progresso persistente quanto os
rastreadores temporários de sessão para as 20 conquistas oficiais.
"""

from collections import deque
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Tuple, Set, Deque
import pygame

from asteroids.core.settings import (
    SHOP_CATALOG,
    DEBRIS_DANCE_TARGET_DODGES,
    DEBRIS_DANCE_MIN_ASTEROID_SPEED,
    DEBRIS_DANCE_PROXIMITY_MARGIN,
    DEBRIS_DANCE_EXIT_HYSTERESIS
)
from asteroids.database.repository import DatabaseManager
from asteroids.entities.lore_fragment import (
    FRAGMENTS_BY_KEY,
    LoreFragmentDefinition,
    get_all_fragments
)
from asteroids.systems.campaign_manager import CAMPAIGN_PHASES_DATA


@dataclass(frozen=True)
class AchievementDefinition:
    """Metadados de uma Conquista oficial do jogo."""
    key: str
    order: int
    category: str
    name: str
    description: str
    condition_text: str
    is_cumulative: bool = False
    target_value: int = 1


# Catálogo Oficial de 20 Conquistas (Categorias A, B, C e D)
ACHIEVEMENT_CATALOG: List[AchievementDefinition] = [
    # -------------------------------------------------------------------------
    # Categoria A — Campanha e Chefes (Progressão)
    # -------------------------------------------------------------------------
    AchievementDefinition(
        key="baptism_of_fire",
        order=1,
        category="Categoria A — Campanha e Chefes",
        name="Batismo de Fogo",
        description="Complete a Fase 1 e sobreviva à emboscada inicial no Cinturão de Asteroides.",
        condition_text="Concluir oficialmente a Fase 1 (O Cerco de Pedra).",
        is_cumulative=False,
        target_value=1
    ),
    AchievementDefinition(
        key="reverse_geology",
        order=2,
        category="Categoria A — Campanha e Chefes",
        name="Geologia Reversa",
        description="Destrua a capitânia pirata disfarçada de Asteroide Vermelho.",
        condition_text="Destruir definitivamente o chefe da Fase 1 (Asteroid Boss).",
        is_cumulative=False,
        target_value=1
    ),
    AchievementDefinition(
        key="orbit_graveyard",
        order=3,
        category="Categoria A — Campanha e Chefes",
        name="Cemitério de Órbita",
        description="Conclua a Fase 2 enfrentando os destroços da órbita marciana.",
        condition_text="Concluir oficialmente a Fase 2.",
        is_cumulative=False,
        target_value=1
    ),
    AchievementDefinition(
        key="space_scrapyard",
        order=4,
        category="Categoria A — Campanha e Chefes",
        name="Ferro-Velho Espacial",
        description="Derrote o Cruzador Pirata \"O Carniça\" na órbita de Marte.",
        condition_text="Derrotar definitivamente o chefe 'O Carniça' na Fase 2.",
        is_cumulative=False,
        target_value=1
    ),
    AchievementDefinition(
        key="shadow_of_phobos",
        order=5,
        category="Categoria A — Campanha e Chefes",
        name="Sombra de Fobos",
        description="Conclua a Fase 3 e desative a Torre de Perfuração dos piratas.",
        condition_text="Concluir oficialmente a Fase 3 desativando a Torre de Perfuração.",
        is_cumulative=False,
        target_value=1
    ),
    AchievementDefinition(
        key="bound_for_echo7",
        order=6,
        category="Categoria A — Campanha e Chefes",
        name="Rumo a Echo-7",
        description="Derrote a nave-mãe \"Ouroboros\" na Fase 4 e proteja a partida da Arca Yggdrasil.",
        condition_text="Derrotar a nave-mãe 'Ouroboros' na Fase 4 e proteger a Arca Yggdrasil.",
        is_cumulative=False,
        target_value=1
    ),

    # -------------------------------------------------------------------------
    # Categoria B — Habilidade e Maestria (Desafio de Pilotagem)
    # -------------------------------------------------------------------------
    AchievementDefinition(
        key="rearguard_ace",
        order=7,
        category="Categoria B — Habilidade e Maestria",
        name="Ás da Retaguarda",
        description="Derrote qualquer Boss sem receber dano direto na fuselagem (apenas escudo ou dano zero).",
        condition_text="Vencer um Boss sem sofrer dano na fuselagem durante o confronto.",
        is_cumulative=False,
        target_value=1
    ),
    AchievementDefinition(
        key="overpowered_boss_kill",
        order=8,
        category="Categoria B — Habilidade e Maestria",
        name="Apelão!",
        description="Derrote um Boss com a super habilidade.",
        condition_text="Derrotar um Boss com contribuição efetiva de dano do Poder Sônico.",
        is_cumulative=False,
        target_value=1
    ),
    AchievementDefinition(
        key="bullseye_30",
        order=9,
        category="Categoria B — Habilidade e Maestria",
        name="Na Mosca",
        description="Acerte 30 disparos consecutivos em inimigos ou asteroides sem errar nenhum tiro no vácuo.",
        condition_text="Atingir alvos válidos em 30 salvas consecutivas sem errar no vácuo.",
        is_cumulative=True,
        target_value=30
    ),
    AchievementDefinition(
        key="quantum_reflex",
        order=10,
        category="Categoria B — Habilidade e Maestria",
        name="Reflexo Quântico",
        description="Destrua 5 OVNIs em um intervalo menor que 4 segundos.",
        condition_text="Abater 5 OVNIs piratas em menos de 4,0s de tempo efetivo de jogo.",
        is_cumulative=True,
        target_value=5
    ),
    AchievementDefinition(
        key="debris_dance",
        order=11,
        category="Categoria B — Habilidade e Maestria",
        name="Dança dos Escombros",
        description="Desvie de 50 asteroides em alta velocidade sem disparar sua arma primária.",
        condition_text="Realizar 50 esquivas próximas de asteroides velozes sem atirar.",
        is_cumulative=True,
        target_value=DEBRIS_DANCE_TARGET_DODGES
    ),

    # -------------------------------------------------------------------------
    # Categoria C — Caça aos Piratas e Destruição (Combate)
    # -------------------------------------------------------------------------
    AchievementDefinition(
        key="ufo_detective",
        order=12,
        category="Categoria C — Caça aos Piratas e Destruição",
        name="Detetive de OVNIs",
        description="Destrua seu primeiro OVNI pirata.",
        condition_text="Destruir 1 OVNI pirata confirmado.",
        is_cumulative=False,
        target_value=1
    ),
    AchievementDefinition(
        key="john_wick",
        order=13,
        category="Categoria C — Caça aos Piratas e Destruição",
        name="John Wick?",
        description="Abata um total acumulado de 100 naves piratas (de qualquer classe).",
        condition_text="Acumular 100 naves piratas destruídas no mesmo save.",
        is_cumulative=True,
        target_value=100
    ),
    AchievementDefinition(
        key="aggressive_mining",
        order=14,
        category="Categoria C — Caça aos Piratas e Destruição",
        name="Mineração Agressiva",
        description="Reduza 250 asteroides a poeira cósmica usando suas armas.",
        condition_text="Destruir 250 asteroides usando as armas da nave.",
        is_cumulative=True,
        target_value=250
    ),
    AchievementDefinition(
        key="double_jeopardy",
        order=15,
        category="Categoria C — Caça aos Piratas e Destruição",
        name="Perigo Duplo",
        description="Faça um OVNI colidir com seu escudo e destruir a nave pirata enquanto você manobra.",
        condition_text="Destruir um OVNI por colisão direta absorvida pelo escudo ativo.",
        is_cumulative=False,
        target_value=1
    ),

    # -------------------------------------------------------------------------
    # Categoria D — Lore, Economia e Upgrades (Exploração e Loja)
    # -------------------------------------------------------------------------
    AchievementDefinition(
        key="vacuum_archaeologist",
        order=16,
        category="Categoria D — Lore, Economia e Upgrades",
        name="Arqueólogo do Vácuo",
        description="Colete todos os 5 Fragmentos de História da Fase 1.",
        condition_text="Coletar os 5 fragmentos narrativos da Fase 1 (O Cerco de Pedra).",
        is_cumulative=True,
        target_value=5
    ),
    AchievementDefinition(
        key="echo7_historian",
        order=17,
        category="Categoria D — Lore, Economia e Upgrades",
        name="Historiador de Echo-7",
        description="Resgate todos os Fragmentos de História espalhados ao longo de toda a campanha.",
        condition_text="Coletar todos os fragmentos de história de todas as fases da campanha.",
        is_cumulative=True,
        target_value=5
    ),
    AchievementDefinition(
        key="pockets_full_of_scrap",
        order=18,
        category="Categoria D — Lore, Economia e Upgrades",
        name="Bolsos Cheios de Sucata",
        description="Acumule 2.500 unidades de moeda no inventário.",
        condition_text="Atingir saldo atual de 2.500 moedas no inventário do save.",
        is_cumulative=True,
        target_value=2500
    ),
    AchievementDefinition(
        key="star_forge",
        order=19,
        category="Categoria D — Lore, Economia e Upgrades",
        name="Forja Estelar",
        description="Compre sua primeira melhoria na loja.",
        condition_text="Adquirir pelo menos 1 melhoria permanente na Loja.",
        is_cumulative=False,
        target_value=1
    ),
    AchievementDefinition(
        key="elite_ship",
        order=20,
        category="Categoria D — Lore, Economia e Upgrades",
        name="Nave de Elite",
        description="Maximize todos os atributos da nave no nível máximo da loja.",
        condition_text="Desbloquear o nível máximo de todos os atributos permanentes da nave na Loja.",
        is_cumulative=True,
        target_value=4
    )
]

ACHIEVEMENTS_BY_KEY: Dict[str, AchievementDefinition] = {
    ach.key: ach for ach in ACHIEVEMENT_CATALOG
}

# Mapeamento estrito de chaves legadas que possuíam critérios 100% equivalentes
EQUIVALENT_LEGACY_KEYS: Dict[str, str] = {
    "last_warrior": "baptism_of_fire",
    "master_dodge": "rearguard_ace",
    "first_blood_space": "ufo_detective",
    "relic_hunter": "vacuum_archaeologist"
}

# Conjunto de fases planejadas para a campanha completa (para Historiador de Echo-7)
EXPECTED_CAMPAIGN_PHASE_IDS: Tuple[str, ...] = (
    "phase_1",
    "phase_2",
    "phase_3",
    "phase_4"
)


@dataclass
class SalvoRecord:
    """Rastreia uma salva de disparo (simples, duplo ou triplo) para 'Na Mosca'."""
    salvo_id: int
    projectile_ids: Set[int] = field(default_factory=set)
    active_projectile_ids: Set[int] = field(default_factory=set)
    hit_confirmed: bool = False
    resolved: bool = False


class SessionCombatTracker:
    """
    Rastreador de estados temporários de tentativa durante a partida.
    Separado das estatísticas permanentes do SQLite; reiniciado a cada nova partida
    ou troca de save.
    """

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.gameplay_time: float = 0.0

        # Na Mosca (30 salvas certeiras consecutivas)
        self._next_salvo_id: int = 1
        self.consecutive_salvo_hits: int = 0
        self.active_salvos: Dict[int, SalvoRecord] = {}
        self.projectile_to_salvo: Dict[int, int] = {}

        # Reflexo Quântico (5 OVNIs em < 4.0s de tempo efetivo de jogo)
        self.ufo_kill_timestamps: Deque[float] = deque()

        # Dança dos Escombros (50 esquivas em alta velocidade sem atirar arma primária)
        self.high_speed_dodges: int = 0
        self.near_asteroids_in_range: Set[int] = set()
        self.counted_dodge_asteroid_ids: Set[int] = set()

        # Rastreadores de confronto contra Boss (Ás da Retaguarda e Apelão!)
        self.boss_fight_active: bool = False
        self.boss_id: str = ""
        self.boss_hull_damaged: bool = False
        self.boss_sonic_damage_total: int = 0
        self.last_boss_damage_source: str = ""

    def advance_gameplay_time(self, dt: float) -> None:
        """Avança o relógio efetivo da partida (não chamado durante PAUSED)."""
        if dt > 0.0:
            self.gameplay_time += dt
            while (
                self.ufo_kill_timestamps
                and (self.gameplay_time - self.ufo_kill_timestamps[0]) >= 4.0
            ):
                self.ufo_kill_timestamps.popleft()

    def start_boss_encounter(self, boss_id: str = "phase_1_asteroid_boss") -> None:
        self.boss_fight_active = True
        self.boss_id = boss_id
        self.boss_hull_damaged = False
        self.boss_sonic_damage_total = 0
        self.last_boss_damage_source = ""

    def record_boss_hull_damage(self) -> None:
        if self.boss_fight_active:
            self.boss_hull_damaged = True

    def record_boss_damage_by_player(self, source: str, damage: int) -> None:
        if not self.boss_fight_active or damage <= 0:
            return
        self.last_boss_damage_source = source
        if source == "sonic":
            self.boss_sonic_damage_total += int(damage)

    def register_primary_weapon_salvo(self, projectiles: List[object]) -> None:
        """
        Registra uma nova ação de disparo (salva de 1, 2 ou 3 projéteis) da arma primária
        e reinicia a contagem temporária de 'Dança dos Escombros'.
        """
        if not projectiles:
            return

        # Qualquer disparo da arma primária reinicia o progresso de 'Dança dos Escombros'
        self.high_speed_dodges = 0
        self.near_asteroids_in_range.clear()
        self.counted_dodge_asteroid_ids.clear()

        salvo_id = self._next_salvo_id
        self._next_salvo_id += 1

        proj_ids = {id(p) for p in projectiles}
        self.active_salvos[salvo_id] = SalvoRecord(
            salvo_id=salvo_id,
            projectile_ids=set(proj_ids),
            active_projectile_ids=set(proj_ids),
            hit_confirmed=False,
            resolved=False
        )
        for pid in proj_ids:
            self.projectile_to_salvo[pid] = salvo_id

    def register_projectile_hit(self, projectile_obj: object) -> bool:
        """
        Marca que um projétil da salva atingiu um alvo válido (asteroide, OVNI ou Boss).
        Retorna True se a sequência de salvas atingiu >= 30 acertos consecutivos.
        """
        pid = id(projectile_obj)
        salvo_id = self.projectile_to_salvo.get(pid)
        if salvo_id is None or salvo_id not in self.active_salvos:
            return False

        record = self.active_salvos[salvo_id]
        record.active_projectile_ids.discard(pid)

        reached_target = False
        if not record.hit_confirmed:
            record.hit_confirmed = True
            record.resolved = True
            self.consecutive_salvo_hits += 1
            if self.consecutive_salvo_hits >= 30:
                reached_target = True

        if not record.active_projectile_ids:
            for p_id in record.projectile_ids:
                self.projectile_to_salvo.pop(p_id, None)
            self.active_salvos.pop(salvo_id, None)

        return reached_target

    def reconcile_active_projectiles(self, live_projectiles_group: pygame.sprite.Group) -> None:
        """
        Verifica salvas cujos projéteis expiraram no vácuo sem atingir nenhum alvo.
        Se todos os projéteis de uma salva desaparecerem sem acerto confirmado,
        reinicia a sequência consecutiva de 'Na Mosca'.
        """
        live_ids = {id(p) for p in live_projectiles_group if not getattr(p, "has_hit", False)}

        for salvo_id in list(self.active_salvos.keys()):
            record = self.active_salvos[salvo_id]
            record.active_projectile_ids.intersection_update(live_ids)

            if not record.active_projectile_ids:
                if not record.hit_confirmed and not record.resolved:
                    self.consecutive_salvo_hits = 0
                    record.resolved = True

                for p_id in record.projectile_ids:
                    self.projectile_to_salvo.pop(p_id, None)
                self.active_salvos.pop(salvo_id, None)

    def register_ufo_kill_timestamp(self) -> bool:
        """
        Registra o instante efetivo de destruição de um OVNI e verifica se 5 OVNIs
        foram destruídos em um intervalo estritamente menor que 4,0 segundos.
        """
        now = self.gameplay_time
        self.ufo_kill_timestamps.append(now)

        while (
            self.ufo_kill_timestamps
            and (now - self.ufo_kill_timestamps[0]) >= 4.0
        ):
            self.ufo_kill_timestamps.popleft()

        return len(self.ufo_kill_timestamps) >= 5

    def update_debris_dance(
        self,
        player_pos: pygame.Vector2,
        player_radius: float,
        player_alive: bool,
        asteroids_group: pygame.sprite.Group
    ) -> bool:
        """
        Detecta esquivas de asteroides em alta velocidade sem disparo da arma primária:
        1. O asteroide deve estar ativo e com velocidade >= DEBRIS_DANCE_MIN_ASTEROID_SPEED.
        2. Entra na zona de quase-colisão quando a distância centro-a-centro é menor ou
           igual a (player_radius + ast.radius + DEBRIS_DANCE_PROXIMITY_MARGIN), sem colidir.
        3. Conta 1 esquiva quando o asteroide se afasta além da zona de histerese
           (> zona + DEBRIS_DANCE_EXIT_HYSTERESIS) com o jogador vivo, sem repetir para
           o mesmo asteroide na mesma passagem.
        """
        if not player_alive:
            return False

        current_frame_ids = set()
        for ast in asteroids_group:
            if getattr(ast, "is_destroyed", False) or getattr(ast, "dissolving", False):
                continue

            ast_id = id(ast)
            current_frame_ids.add(ast_id)
            speed = ast.velocity.length()
            if speed < DEBRIS_DANCE_MIN_ASTEROID_SPEED:
                continue

            dist = player_pos.distance_to(ast.pos)
            collision_threshold = (player_radius + ast.radius) * 0.85
            entry_threshold = player_radius + ast.radius + DEBRIS_DANCE_PROXIMITY_MARGIN
            exit_threshold = entry_threshold + DEBRIS_DANCE_EXIT_HYSTERESIS

            if collision_threshold < dist <= entry_threshold:
                if ast_id not in self.counted_dodge_asteroid_ids:
                    self.near_asteroids_in_range.add(ast_id)
            elif dist > exit_threshold:
                if ast_id in self.near_asteroids_in_range:
                    self.near_asteroids_in_range.discard(ast_id)
                    if ast_id not in self.counted_dodge_asteroid_ids:
                        self.counted_dodge_asteroid_ids.add(ast_id)
                        self.high_speed_dodges += 1

        # Limpa apenas IDs de asteroides que não estão mais presentes e já foram contabilizados
        for tracked_id in list(self.counted_dodge_asteroid_ids):
            if tracked_id not in current_frame_ids:
                self.counted_dodge_asteroid_ids.discard(tracked_id)

        for tracked_id in list(self.near_asteroids_in_range):
            if tracked_id not in current_frame_ids:
                self.near_asteroids_in_range.discard(tracked_id)

        return self.high_speed_dodges >= DEBRIS_DANCE_TARGET_DODGES


class AchievementAndLoreSystem:
    """
    Coordena de maneira centralizada e transacional:
    - Coleta física e desbloqueio por recompensa de Fragmentos Narrativos
    - Avaliação e desbloqueio idempotente das 20 Conquistas por save_id
    - Consulta formatada de Conquistas e Fragmentos para a interface
    """

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db
        self.session = SessionCombatTracker()
        self._cached_save_id: Optional[int] = None
        self._cached_unlocked_keys: Set[str] = set()
        self._cached_ufo_kills: int = 0
        self._cached_weapon_ast_kills: int = 0
        self._pending_ufo_kills_db: int = 0
        self._pending_weapon_ast_kills_db: int = 0

    def _ensure_save_cache(self, save_id: int) -> None:
        """Carrega os contadores e conquistas do save uma única vez para a memória."""
        if self._cached_save_id == save_id:
            return
        self.flush_pending_stats()
        self._cached_save_id = save_id
        self._cached_unlocked_keys = set(self.db.get_unlocked_achievements(save_id).keys())
        self._cached_ufo_kills = self.db.get_total_ufos_destroyed(save_id)
        self._cached_weapon_ast_kills = self.db.get_weapon_asteroids_destroyed(save_id)
        self._pending_ufo_kills_db = 0
        self._pending_weapon_ast_kills_db = 0

    def flush_pending_stats(self) -> None:
        """Persiste em lote no SQLite quaisquer abates acumulados durante a sessão."""
        if self._cached_save_id is None:
            return
        if self._pending_ufo_kills_db > 0:
            self._cached_ufo_kills = self.db.increment_ufo_kills(
                self._cached_save_id, count=self._pending_ufo_kills_db
            )
            self._pending_ufo_kills_db = 0
        if self._pending_weapon_ast_kills_db > 0:
            self._cached_weapon_ast_kills = self.db.increment_weapon_asteroid_kills(
                self._cached_save_id, count=self._pending_weapon_ast_kills_db
            )
            self._pending_weapon_ast_kills_db = 0

    def reset_session_trackers(self) -> None:
        """Salva estatísticas pendentes e reinicia os rastreadores temporários de tentativa."""
        self.flush_pending_stats()
        self.session.reset()

    def _try_unlock(
        self, save_id: int, achievement_key: str
    ) -> Optional[AchievementDefinition]:
        if achievement_key not in ACHIEVEMENTS_BY_KEY:
            return None
        self._ensure_save_cache(save_id)
        if achievement_key in self._cached_unlocked_keys:
            return None
        self.flush_pending_stats()
        if self.db.unlock_achievement(save_id, achievement_key):
            self._cached_unlocked_keys.add(achievement_key)
            return ACHIEVEMENTS_BY_KEY[achievement_key]
        self._cached_unlocked_keys.add(achievement_key)
        return None

    def _try_unlock(
        self, save_id: int, achievement_key: str
    ) -> Optional[AchievementDefinition]:
        if achievement_key not in ACHIEVEMENTS_BY_KEY:
            return None
        if self.db.unlock_achievement(save_id, achievement_key):
            return ACHIEVEMENTS_BY_KEY[achievement_key]
        return None

    def sync_save_state(self, save_id: Optional[int]) -> List[AchievementDefinition]:
        """
        Garante de forma não-destrutiva que:
        1. Conquistas legadas com critério equivalente sejam preservadas nas novas chaves.
        2. Condições persistentes já satisfeitas no save (ex.: 100 OVNIs, 2.500 moedas,
           5 fragmentos da Fase 1, melhorias na loja) estejam sincronizadas.
        """
        if save_id is None:
            return []

        unlocked_map = self.db.get_unlocked_achievements(save_id)
        for old_key, new_key in EQUIVALENT_LEGACY_KEYS.items():
            if old_key in unlocked_map and new_key not in unlocked_map:
                self.db.unlock_achievement(save_id, new_key)

        newly_unlocked: List[AchievementDefinition] = []

        # Verifica conquistas de progresso persistente já compridas pelo save
        total_ufos = self.db.get_total_ufos_destroyed(save_id)
        if total_ufos >= 1:
            ach = self._try_unlock(save_id, "ufo_detective")
            if ach:
                newly_unlocked.append(ach)
        if total_ufos >= 100:
            ach = self._try_unlock(save_id, "john_wick")
            if ach:
                newly_unlocked.append(ach)

        total_weapon_asts = self.db.get_weapon_asteroids_destroyed(save_id)
        if total_weapon_asts >= 250:
            ach = self._try_unlock(save_id, "aggressive_mining")
            if ach:
                newly_unlocked.append(ach)

        if self.db.has_boss_reward_event(save_id):
            ach = self._try_unlock(save_id, "reverse_geology")
            if ach:
                newly_unlocked.append(ach)

        if self.db.is_phase_completed(save_id, "phase_1"):
            ach = self._try_unlock(save_id, "baptism_of_fire")
            if ach:
                newly_unlocked.append(ach)

        newly_unlocked.extend(self.check_coin_balance_achievements(save_id))
        newly_unlocked.extend(self.check_shop_achievements(save_id))
        newly_unlocked.extend(self._check_lore_achievements(save_id))
        return newly_unlocked

    # =========================================================================
    # EVENTOS DE COMBATE, HABILIDADES E CAMPANHA
    # =========================================================================

    def on_primary_weapon_fired(self, projectiles: List[object]) -> None:
        """Registra uma salva disparada pela arma primária."""
        self.session.register_primary_weapon_salvo(projectiles)

    def on_player_projectile_hit_target(
        self, save_id: Optional[int], projectile_obj: object
    ) -> List[AchievementDefinition]:
        """Notifica que um projétil da nave atingiu um asteroide, OVNI ou Boss."""
        reached_30 = self.session.register_projectile_hit(projectile_obj)
        if reached_30 and save_id is not None:
            ach = self._try_unlock(save_id, "bullseye_30")
            if ach:
                return [ach]
        return []

    def update_realtime_combat_checks(
        self,
        dt: float,
        save_id: Optional[int],
        player_pos: pygame.Vector2,
        player_radius: float,
        player_alive: bool,
        asteroids_group: pygame.sprite.Group,
        projectiles_group: pygame.sprite.Group
    ) -> List[AchievementDefinition]:
        """
        Atualizado a cada frame de simulação ativa (nunca em PAUSED):
        - Avança o tempo efetivo de jogo para 'Reflexo Quântico'
        - Reconcilia projéteis expirados no vácuo para 'Na Mosca'
        - Avalia esquivas em alta velocidade para 'Dança dos Escombros'
        """
        self.session.advance_gameplay_time(dt)
        self.session.reconcile_active_projectiles(projectiles_group)

        newly_unlocked: List[AchievementDefinition] = []
        if self.session.update_debris_dance(
            player_pos=player_pos,
            player_radius=player_radius,
            player_alive=player_alive,
            asteroids_group=asteroids_group
        ):
            if save_id is not None:
                ach = self._try_unlock(save_id, "debris_dance")
                if ach:
                    newly_unlocked.append(ach)

        return newly_unlocked

    def on_asteroid_destroyed_by_weapon(
        self,
        save_id: Optional[int],
        count: int = 1,
        defer_db_write: bool = False
    ) -> List[AchievementDefinition]:
        if save_id is None or count <= 0:
            return []

        self._ensure_save_cache(save_id)
        if defer_db_write:
            self._pending_weapon_ast_kills_db += count
            self._cached_weapon_ast_kills += count
        else:
            self._cached_weapon_ast_kills = self.db.increment_weapon_asteroid_kills(
                save_id, count=count
            )

        newly_unlocked: List[AchievementDefinition] = []
        if self._cached_weapon_ast_kills >= 250:
            ach = self._try_unlock(save_id, "aggressive_mining")
            if ach:
                newly_unlocked.append(ach)
        return newly_unlocked

    def on_ufo_destroyed(
        self,
        save_id: Optional[int],
        count: int = 1,
        by_shield_ram: bool = False,
        player_survived: bool = True,
        defer_db_write: bool = False
    ) -> List[AchievementDefinition]:
        if save_id is None or count <= 0:
            return []

        self._ensure_save_cache(save_id)
        if defer_db_write:
            self._pending_ufo_kills_db += count
            self._cached_ufo_kills += count
        else:
            self._cached_ufo_kills = self.db.increment_ufo_kills(save_id, count=count)

        newly_unlocked: List[AchievementDefinition] = []

        if self._cached_ufo_kills >= 1:
            ach = self._try_unlock(save_id, "ufo_detective")
            if ach:
                newly_unlocked.append(ach)

        if self._cached_ufo_kills >= 100:
            ach = self._try_unlock(save_id, "john_wick")
            if ach:
                newly_unlocked.append(ach)

        if self.session.register_ufo_kill_timestamp():
            ach = self._try_unlock(save_id, "quantum_reflex")
            if ach:
                newly_unlocked.append(ach)

        if by_shield_ram and player_survived:
            ach = self._try_unlock(save_id, "double_jeopardy")
            if ach:
                newly_unlocked.append(ach)

        return newly_unlocked

    def on_boss_encounter_started(self, boss_id: str = "phase_1_asteroid_boss") -> None:
        """Inicia o rastreamento do confronto contra um Boss."""
        self.session.start_boss_encounter(boss_id)

    def on_boss_damaged(self, source: str, damage: int) -> None:
        """Registra dano efetivo causado ao Boss ('projectile' ou 'sonic')."""
        self.session.record_boss_damage_by_player(source, damage)

    def on_player_hull_damaged_in_boss_fight(self) -> None:
        """Marca que a fuselagem recebeu dano real (sem escudo) durante a luta contra o Boss."""
        self.session.record_boss_hull_damage()

    def on_boss_defeated(
        self,
        save_id: Optional[int],
        boss_id: str = "phase_1_asteroid_boss",
        hull_damage_taken: bool = False
    ) -> Tuple[Optional[LoreFragmentDefinition], List[AchievementDefinition]]:
        """
        Acionado quando um Boss é definitivamente derrotado:
        - Verifica a identidade do Boss ('phase_1_asteroid_boss' -> 'Geologia Reversa';
          'phase_2_carnica_boss' -> 'Ferro-Velho Espacial')
        - Avalia 'Ás da Retaguarda' (se nenhum dano direto na fuselagem ocorreu)
        - Avalia 'Apelão!' (se o Poder Sônico causou dano efetivo ao Boss no combate)
        - Concede o fragmento narrativo #4 na Fase 1
        """
        if save_id is None:
            return None, []

        newly_unlocked: List[AchievementDefinition] = []
        effective_hull_damaged = hull_damage_taken or self.session.boss_hull_damaged

        # 1. Identidade específica do Boss
        if boss_id == "phase_1_asteroid_boss":
            ach = self._try_unlock(save_id, "reverse_geology")
            if ach:
                newly_unlocked.append(ach)
        elif boss_id == "phase_2_carnica_boss":
            ach = self._try_unlock(save_id, "space_scrapyard")
            if ach:
                newly_unlocked.append(ach)

        # 2. Ás da Retaguarda (qualquer Boss derrotado sem dano direto na fuselagem)
        if not effective_hull_damaged:
            ach = self._try_unlock(save_id, "rearguard_ace")
            if ach:
                newly_unlocked.append(ach)

        # 3. Apelão! (Poder Sônico contribuiu efetivamente com dano para a derrota do Boss)
        if (
            self.session.boss_sonic_damage_total > 0
            or self.session.last_boss_damage_source == "sonic"
        ):
            ach = self._try_unlock(save_id, "overpowered_boss_kill")
            if ach:
                newly_unlocked.append(ach)

        # 4. Fragmento de recompensa do Boss da Fase 1
        frag_def = None
        if boss_id == "phase_1_asteroid_boss":
            frag_def, frag_achs = self.collect_or_award_fragment(
                save_id=save_id,
                fragment_key="orion_frag_4_boss_core",
                expected_method="reward_event"
            )
            newly_unlocked.extend(frag_achs)

        self.session.boss_fight_active = False
        return frag_def, newly_unlocked

    # Alias de compatibilidade com chamadas existentes
    def on_prologue_boss_defeated(
        self,
        save_id: Optional[int],
        hull_damage_taken: bool
    ) -> Tuple[Optional[LoreFragmentDefinition], List[AchievementDefinition]]:
        return self.on_boss_defeated(
            save_id=save_id,
            boss_id="phase_1_asteroid_boss",
            hull_damage_taken=hull_damage_taken
        )

    def on_phase_officially_completed(
        self,
        save_id: Optional[int],
        phase_id: str = "phase_1",
        drilling_tower_disabled: bool = False,
        ouroboros_defeated_and_ark_protected: bool = False
    ) -> Tuple[Optional[LoreFragmentDefinition], List[AchievementDefinition]]:
        """
        Acionado quando uma fase da campanha é oficialmente concluída:
        - Fase 1 ('phase_1'): desbloqueia 'Batismo de Fogo' e concede o fragmento #5
        - Fase 2 ('phase_2'): desbloqueia 'Cemitério de Órbita'
        - Fase 3 ('phase_3'): desbloqueia 'Sombra de Fobos' (requer torre desativada)
        - Fase 4 ('phase_4'): desbloqueia 'Rumo a Echo-7' (requer Ouroboros derrotada e Arca protegida)
        """
        if save_id is None:
            return None, []

        self.db.mark_phase_completed(save_id, phase_id)
        newly_unlocked: List[AchievementDefinition] = []

        if phase_id == "phase_1":
            ach = self._try_unlock(save_id, "baptism_of_fire")
            if ach:
                newly_unlocked.append(ach)

            frag_def, frag_achs = self.collect_or_award_fragment(
                save_id=save_id,
                fragment_key="orion_frag_5_prologue_victory",
                expected_method="reward_event"
            )
            newly_unlocked.extend(frag_achs)
            return frag_def, newly_unlocked

        if phase_id == "phase_2":
            ach = self._try_unlock(save_id, "orbit_graveyard")
            if ach:
                newly_unlocked.append(ach)

        elif phase_id == "phase_3" and drilling_tower_disabled:
            ach = self._try_unlock(save_id, "shadow_of_phobos")
            if ach:
                newly_unlocked.append(ach)

        elif phase_id == "phase_4" and ouroboros_defeated_and_ark_protected:
            ach = self._try_unlock(save_id, "bound_for_echo7")
            if ach:
                newly_unlocked.append(ach)

        return None, newly_unlocked

    # =========================================================================
    # EVENTOS DE LORE, ECONOMIA E UPGRADES (CATEGORIA D)
    # =========================================================================

    def _check_lore_achievements(self, save_id: int) -> List[AchievementDefinition]:
        newly_unlocked: List[AchievementDefinition] = []
        collected_map = self.db.get_collected_fragments(save_id)
        collected_keys = set(collected_map.keys())

        all_fragments = get_all_fragments()
        phase1_keys = {f.key for f in all_fragments if f.phase_id == "phase_1"}

        # 16. Arqueólogo do Vácuo: todos os 5 fragmentos da Fase 1 coletados
        if len(phase1_keys) >= 5 and phase1_keys.issubset(collected_keys):
            ach = self._try_unlock(save_id, "vacuum_archaeologist")
            if ach:
                newly_unlocked.append(ach)

        # 17. Historiador de Echo-7: todos os fragmentos de todas as fases da campanha
        registered_phase_ids = {p.phase_id for p in CAMPAIGN_PHASES_DATA}
        fragments_phase_ids = {f.phase_id for f in all_fragments}
        all_campaign_phases_present = all(
            pid in registered_phase_ids and pid in fragments_phase_ids
            for pid in EXPECTED_CAMPAIGN_PHASE_IDS
        )
        all_catalog_keys = {f.key for f in all_fragments}
        if (
            all_campaign_phases_present
            and all_catalog_keys
            and all_catalog_keys.issubset(collected_keys)
        ):
            ach = self._try_unlock(save_id, "echo7_historian")
            if ach:
                newly_unlocked.append(ach)

        return newly_unlocked

    def collect_or_award_fragment(
        self,
        save_id: Optional[int],
        fragment_key: str,
        expected_method: Optional[str] = None
    ) -> Tuple[Optional[LoreFragmentDefinition], List[AchievementDefinition]]:
        """
        Persiste a coleta de um fragmento narrativo e avalia 'Arqueólogo do Vácuo'
        e 'Historiador de Echo-7'.
        """
        if save_id is None or fragment_key not in FRAGMENTS_BY_KEY:
            return None, []

        frag_def = FRAGMENTS_BY_KEY[fragment_key]
        if expected_method is not None and frag_def.obtain_method != expected_method:
            return None, []

        was_new = self.db.collect_fragment(save_id, fragment_key)
        if not was_new:
            return None, []

        newly_unlocked = self._check_lore_achievements(save_id)
        return frag_def, newly_unlocked

    def check_coin_balance_achievements(
        self, save_id: Optional[int], current_balance: Optional[int] = None
    ) -> List[AchievementDefinition]:
        """
        Verifica se o saldo atual de moedas no inventário do save atingiu >= 2.500
        para desbloquear 'Bolsos Cheios de Sucata'.
        """
        if save_id is None:
            return []

        balance = (
            int(current_balance)
            if current_balance is not None
            else self.db.get_save_coins(save_id)
        )
        if balance >= 2500:
            ach = self._try_unlock(save_id, "pockets_full_of_scrap")
            if ach:
                return [ach]
        return []

    @staticmethod
    def _count_maxed_ship_attributes(unlocked_upgrades: Set[str]) -> Tuple[int, int]:
        """
        Consulta os atributos permanentes reais da nave definidos pela Loja e verifica
        quantos atingiram seu nível máximo:
        1. Capacidade de Escudo ('extra_shield' — Nível Máximo)
        2. Armamento Inicial ('starter_triple_shot' — Nível 3 Máximo)
        3. Resfriamento Térmico ('cooling_level_2' — Nível 2 Máximo)
        4. Super Habilidade / Poder Sônico ('sonic_power' — Desbloqueado)
        (Exclui consumíveis como 'extra_life', moedas e fragmentos).
        """
        max_Checks = [
            "extra_shield" in unlocked_upgrades,
            "starter_triple_shot" in unlocked_upgrades,
            "cooling_level_2" in unlocked_upgrades,
            "sonic_power" in unlocked_upgrades
        ]
        return sum(1 for ok in max_Checks if ok), len(max_Checks)

    def check_shop_achievements(
        self, save_id: Optional[int]
    ) -> List[AchievementDefinition]:
        """
        Avalia as conquistas da Loja a partir das melhorias permanentes adquiridas no save:
        - 'Forja Estelar': pelo menos 1 melhoria permanente comprada (ignora consumíveis)
        - 'Nave de Elite': todos os atributos permanentes da nave maximizados na loja
        """
        if save_id is None:
            return []

        permanent_keys = {
            k for k, data in SHOP_CATALOG.items() if data.get("type") == "permanent"
        }
        unlocked_set = set(self.db.get_unlocked_upgrades(save_id)).intersection(permanent_keys)

        newly_unlocked: List[AchievementDefinition] = []
        if len(unlocked_set) >= 1:
            ach = self._try_unlock(save_id, "star_forge")
            if ach:
                newly_unlocked.append(ach)

        maxed_count, total_attributes = self._count_maxed_ship_attributes(unlocked_set)
        if maxed_count >= total_attributes:
            ach = self._try_unlock(save_id, "elite_ship")
            if ach:
                newly_unlocked.append(ach)

        return newly_unlocked

    # =========================================================================
    # CONSULTAS ESTRUTURADAS PARA A TELA "FRAGMENTOS & CONQUISTAS"
    # =========================================================================

    def get_achievements_view_for_save(self, save_id: int) -> List[Dict[str, Any]]:
        """
        Retorna a lista completa das 20 conquistas com estado, categoria,
        progresso atual/alvo e data de desbloqueio exclusiva do save_id informado.
        """
        self.sync_save_state(save_id)

        unlocked_map = self.db.get_unlocked_achievements(save_id)
        collected_map = self.db.get_collected_fragments(save_id)
        total_ufos = self.db.get_total_ufos_destroyed(save_id)
        total_weapon_asts = self.db.get_weapon_asteroids_destroyed(save_id)
        current_coins = self.db.get_save_coins(save_id)
        unlocked_upgrades = set(self.db.get_unlocked_upgrades(save_id))

        all_fragments = get_all_fragments()
        phase1_frag_keys = {f.key for f in all_fragments if f.phase_id == "phase_1"}
        phase1_collected = len(phase1_frag_keys.intersection(set(collected_map.keys())))

        # Para Historiador de Echo-7, exibe o total catalogado (ou mínimo de 20 para a campanha de 4 fases)
        registered_phase_ids = {p.phase_id for p in CAMPAIGN_PHASES_DATA}
        all_phases_ready = all(pid in registered_phase_ids for pid in EXPECTED_CAMPAIGN_PHASE_IDS)
        campaign_frag_target = len(all_fragments) if all_phases_ready else max(len(all_fragments) * 4, 20)
        total_collected_frags = len(collected_map)

        maxed_attrs, total_attrs = self._count_maxed_ship_attributes(unlocked_upgrades)

        view_list: List[Dict[str, Any]] = []
        for ach in ACHIEVEMENT_CATALOG:
            is_unlocked = ach.key in unlocked_map
            unlocked_at = unlocked_map.get(ach.key)

            if ach.key == "john_wick":
                target = 100
                current = target if is_unlocked else min(target, total_ufos)
            elif ach.key == "aggressive_mining":
                target = 250
                current = target if is_unlocked else min(target, total_weapon_asts)
            elif ach.key == "vacuum_archaeologist":
                target = max(5, len(phase1_frag_keys))
                current = target if is_unlocked else min(target, phase1_collected)
            elif ach.key == "echo7_historian":
                target = campaign_frag_target
                current = target if is_unlocked else min(target, total_collected_frags)
            elif ach.key == "pockets_full_of_scrap":
                target = 2500
                current = target if is_unlocked else min(target, current_coins)
            elif ach.key == "elite_ship":
                target = total_attrs
                current = target if is_unlocked else min(target, maxed_attrs)
            elif ach.key == "bullseye_30":
                target = 30
                current = target if is_unlocked else min(target, self.session.consecutive_salvo_hits)
            elif ach.key == "quantum_reflex":
                target = 5
                current = target if is_unlocked else min(target, len(self.session.ufo_kill_timestamps))
            elif ach.key == "debris_dance":
                target = DEBRIS_DANCE_TARGET_DODGES
                current = target if is_unlocked else min(target, self.session.high_speed_dodges)
            else:
                target = 1
                current = 1 if is_unlocked else 0

            view_list.append({
                "key": ach.key,
                "order": ach.order,
                "category": ach.category,
                "name": f"{ach.order:02d}. {ach.name}",
                "raw_name": ach.name,
                "description": ach.description,
                "condition_text": ach.condition_text,
                "is_unlocked": is_unlocked,
                "unlocked_at": unlocked_at,
                "is_cumulative": ach.is_cumulative,
                "current": current,
                "target": target,
                "progress_text": f"{current}/{target}"
            })
        return view_list

    def get_fragments_view_for_save(self, save_id: int) -> List[Dict[str, Any]]:
        """
        Retorna a lista de fragmentos narrativos para o save_id informado.
        Fragmentos ainda não coletados ocultam seu título e texto real.
        """
        collected_map = self.db.get_collected_fragments(save_id)
        view_list: List[Dict[str, Any]] = []

        for frag in get_all_fragments():
            is_collected = frag.key in collected_map
            collected_at = collected_map.get(frag.key)

            view_list.append({
                "key": frag.key,
                "order": frag.order,
                "title": frag.title if is_collected else f"Registro Desconhecido #{frag.order:02d}",
                "real_title": frag.title,
                "phase_id": frag.phase_id,
                "phase_label": "Fase 1 — O Cerco de Pedra" if frag.phase_id == "phase_1" else frag.phase_id,
                "sector": frag.sector,
                "category": frag.category if is_collected else "Dados Criptografados",
                "obtain_method": frag.obtain_method,
                "unlock_condition": frag.unlock_condition,
                "is_collected": is_collected,
                "collected_at": collected_at,
                "narrative_text": (
                    frag.narrative_text
                    if is_collected
                    else "Este fragmento de história ainda não foi recuperado no Setor Órion."
                )
            })
        return view_list