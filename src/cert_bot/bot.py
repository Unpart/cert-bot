from __future__ import annotations

import asyncio
import logging

import discord
from discord import app_commands

from cert_bot.config import BotConfig, load_config
from cert_bot.formatter import build_schedule_embed
from cert_bot.providers import ScheduleService
from cert_bot.storage import FavoriteStore

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("cert_bot")


class CertCommandTree(app_commands.CommandTree):
    """CommandTree that optionally restricts commands to a single channel."""

    def __init__(self, client: CertBotClient) -> None:
        super().__init__(client)
        self._bot_client = client

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        allowed_id = self._bot_client.config.allowed_channel_id
        if allowed_id is None or interaction.channel_id == allowed_id:
            return True

        # Autocomplete interactions cannot send a message response
        if interaction.type == discord.InteractionType.autocomplete:
            return False

        await interaction.response.send_message(
            f"❌ 이 봇은 <#{allowed_id}> 채널에서만 사용할 수 있습니다.",
            ephemeral=True,
        )
        return False


class CertBotClient(discord.Client):
    """Discord client hosting slash commands for certification schedules."""

    def __init__(self, config: BotConfig) -> None:
        intents = discord.Intents.default()
        super().__init__(intents=intents)
        self.config = config
        self.tree = CertCommandTree(self)
        self.schedules = ScheduleService(
            default_schedules_path=config.default_schedules_path,
            cache_ttl_seconds=config.cache_ttl_seconds,
        )
        self.favorites = FavoriteStore(config.favorites_path)

    async def setup_hook(self) -> None:
        register_commands(self)
        if self.config.guild_id is not None:
            guild = discord.Object(id=self.config.guild_id)
            try:
                self.tree.copy_global_to(guild=guild)
                synced = await self.tree.sync(guild=guild)
                logger.info(
                    "길드(%s)에 슬래시 명령어 %d개 동기화 완료",
                    self.config.guild_id,
                    len(synced),
                )
                return
            except discord.Forbidden:
                logger.warning(
                    "길드(%s) 동기화 실패 (403 Missing Access): 봇이 해당 서버에 초대되지 않았거나 "
                    "applications.commands 권한이 없습니다. 글로벌 동기화로 전환합니다.",
                    self.config.guild_id,
                )

        synced = await self.tree.sync()
        logger.info("글로벌 슬래시 명령어 %d개 동기화 완료", len(synced))

    async def on_ready(self) -> None:
        logger.info("로그인 완료: %s (ID: %s)", self.user, self.user.id if self.user else "-")


def register_commands(client: CertBotClient) -> None:
    """Register slash commands and command groups on the bot tree."""

    async def cert_autocomplete(
        interaction: discord.Interaction, current: str
    ) -> list[app_commands.Choice[str]]:
        needle = current.strip().lower().replace(" ", "")
        choices: list[app_commands.Choice[str]] = []
        for cert in client.schedules.list_certs():
            haystack = " ".join([cert.cert_id, cert.name, *cert.aliases]).lower().replace(" ", "")
            if not needle or needle in haystack:
                choices.append(app_commands.Choice(name=cert.name, value=cert.cert_id))
        return choices[:25]

    async def user_favorite_autocomplete(
        interaction: discord.Interaction, current: str
    ) -> list[app_commands.Choice[str]]:
        fav_ids = await client.favorites.get_favorites(interaction.user.id)
        needle = current.strip().lower().replace(" ", "")
        choices: list[app_commands.Choice[str]] = []
        for cert_id in fav_ids:
            cert = client.schedules.resolve_cert(cert_id)
            if cert is None:
                continue
            if not needle or needle in cert.name.lower().replace(" ", "") or needle in cert.cert_id:
                choices.append(app_commands.Choice(name=cert.name, value=cert.cert_id))
        return choices[:25]

    @client.tree.command(
        name="일정",
        description="즐겨찾기한 자격증(또는 선택한 자격증)의 다가오는 시험 일정을 조회합니다.",
    )
    @app_commands.describe(
        자격증="특정 자격증만 조회하려면 선택하세요 (비워두면 내 즐겨찾기 전체 조회)",
        새로고침="캐시를 무시하고 공식 사이트에서 최신 일정을 다시 가져옵니다",
    )
    @app_commands.autocomplete(자격증=cert_autocomplete)
    async def schedule_command(
        interaction: discord.Interaction,
        자격증: str | None = None,
        새로고침: bool = False,
    ) -> None:
        await interaction.response.defer(thinking=True)

        if 자격증:
            cert = client.schedules.resolve_cert(자격증)
            if cert is None:
                await interaction.followup.send(
                    f"❌ `{자격증}`에 해당하는 자격증을 찾지 못했습니다. `/자격증목록`으로 지원 목록을 확인해주세요.",
                    ephemeral=True,
                )
                return
            target_ids = [cert.cert_id]
        else:
            target_ids = await client.favorites.get_favorites(interaction.user.id)
            if not target_ids:
                await interaction.followup.send(
                    "⭐ 아직 즐겨찾기한 자격증이 없습니다!\n"
                    "`/즐겨찾기 추가` 명령어로 원하는 자격증(예: 빅데이터분석기사, 정보보안기사, 토익, 오픽)을 먼저 등록해보세요.",
                    ephemeral=True,
                )
                return

        results = await asyncio.gather(
            *(
                client.schedules.get_schedule(cid, force_refresh=새로고침)
                for cid in target_ids
                if cid in client.schedules.providers
            )
        )

        if not results:
            await interaction.followup.send(
                "조회할 수 있는 유효한 자격증이 없습니다.", ephemeral=True
            )
            return

        embeds = [build_schedule_embed(res) for res in results]
        # Discord allows up to 10 embeds per message
        for i in range(0, len(embeds), 10):
            chunk = embeds[i : i + 10]
            if i == 0:
                await interaction.followup.send(
                    content=f"📌 **{interaction.user.display_name}**님의 자격증 시험 일정입니다."
                    if not 자격증
                    else None,
                    embeds=chunk,
                )
            else:
                await interaction.followup.send(embeds=chunk)

    fav_group = app_commands.Group(
        name="즐겨찾기",
        description="내 자격증 즐겨찾기 목록을 관리합니다.",
    )

    @fav_group.command(name="추가", description="자격증을 내 즐겨찾기에 추가합니다.")
    @app_commands.describe(자격증="추가할 자격증을 선택하거나 입력하세요")
    @app_commands.autocomplete(자격증=cert_autocomplete)
    async def fav_add(interaction: discord.Interaction, 자격증: str) -> None:
        cert = client.schedules.resolve_cert(자격증)
        if cert is None:
            await interaction.response.send_message(
                f"❌ `{자격증}`은(는) 지원하지 않는 자격증입니다. `/자격증목록`으로 확인해주세요.",
                ephemeral=True,
            )
            return

        added = await client.favorites.add_favorite(interaction.user.id, cert.cert_id)
        if not added:
            await interaction.response.send_message(
                f"ℹ️ **{cert.name}**은(는) 이미 즐겨찾기에 등록되어 있습니다.",
                ephemeral=True,
            )
            return

        await interaction.response.send_message(
            f"⭐ **{cert.name}**을(를) 즐겨찾기에 추가했습니다! 이제 `/일정`으로 바로 조회할 수 있습니다.",
            ephemeral=True,
        )

    @fav_group.command(name="삭제", description="즐겨찾기에서 자격증을 제거합니다.")
    @app_commands.describe(자격증="삭제할 자격증을 선택하세요")
    @app_commands.autocomplete(자격증=user_favorite_autocomplete)
    async def fav_remove(interaction: discord.Interaction, 자격증: str) -> None:
        cert = client.schedules.resolve_cert(자격증)
        target_id = cert.cert_id if cert else 자격증
        removed = await client.favorites.remove_favorite(interaction.user.id, target_id)
        if not removed:
            await interaction.response.send_message(
                f"❌ 즐겨찾기에서 `{자격증}`을(를) 찾지 못했습니다.",
                ephemeral=True,
            )
            return

        display = cert.name if cert else 자격증
        await interaction.response.send_message(
            f"🗑️ **{display}**을(를) 즐겨찾기에서 삭제했습니다.",
            ephemeral=True,
        )

    @fav_group.command(name="목록", description="내가 즐겨찾기한 자격증 목록을 확인합니다.")
    async def fav_list(interaction: discord.Interaction) -> None:
        fav_ids = await client.favorites.get_favorites(interaction.user.id)
        if not fav_ids:
            await interaction.response.send_message(
                "⭐ 즐겨찾기한 자격증이 없습니다. `/즐겨찾기 추가`로 등록해보세요!",
                ephemeral=True,
            )
            return

        lines: list[str] = []
        for idx, cid in enumerate(fav_ids, start=1):
            cert = client.schedules.resolve_cert(cid)
            if cert:
                lines.append(f"{idx}. **{cert.name}** (`{cert.category}`)")
            else:
                lines.append(f"{idx}. `{cid}` (알 수 없음)")

        embed = discord.Embed(
            title=f"⭐ {interaction.user.display_name}님의 즐겨찾기 목록",
            description="\n".join(lines),
            color=0xF59E0B,
        )
        embed.set_footer(text="/일정 명령어로 등록된 자격증의 시험 일정을 한 번에 확인할 수 있습니다.")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @fav_group.command(name="초기화", description="내 즐겨찾기 목록을 모두 비웁니다.")
    async def fav_clear(interaction: discord.Interaction) -> None:
        count = await client.favorites.clear_favorites(interaction.user.id)
        await interaction.response.send_message(
            f"🧹 즐겨찾기 {count}개를 모두 비웠습니다.",
            ephemeral=True,
        )

    client.tree.add_command(fav_group)

    @client.tree.command(
        name="자격증목록",
        description="봇에서 조회 가능한 모든 자격증 및 어학시험 목록을 확인합니다.",
    )
    async def list_certs_command(interaction: discord.Interaction) -> None:
        embed = discord.Embed(
            title="📚 지원 자격증 & 어학시험 목록",
            description="`/즐겨찾기 추가` 또는 `/일정` 명령어에서 아래 자격증을 선택할 수 있습니다.",
            color=0x6366F1,
        )
        for cert in client.schedules.list_certs():
            kind = "상시 시험" if cert.is_always_open else "정기 시험"
            fee_line = f"\n• 응시료: {cert.fee}" if cert.fee else ""
            embed.add_field(
                name=f"{cert.name} (`{cert.cert_id}`)",
                value=f"• 주관: {cert.organizer}\n• 유형: {cert.category} / {kind}{fee_line}\n• [공식 사이트]({cert.official_url})",
                inline=False,
            )
        await interaction.response.send_message(embed=embed, ephemeral=True)


def main() -> None:
    config = load_config()
    bot = CertBotClient(config)
    bot.run(config.discord_token)


if __name__ == "__main__":
    main()
