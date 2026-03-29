from typing import Awaitable, Callable

import discord

PageFactory = Callable[[int], Awaitable[discord.Embed]]


class PaginationView(discord.ui.View):
    def __init__(self, page_factory: PageFactory, total_pages: int, timeout: float = 120):
        super().__init__(timeout=timeout)
        self.page_factory = page_factory
        self.total_pages = total_pages
        self.current_page = 0
        self.message: discord.Message | None = None
        self._update_buttons()

    def _update_buttons(self) -> None:
        self.btn_prev.disabled = self.current_page == 0
        self.btn_next.disabled = self.current_page >= self.total_pages - 1

    @discord.ui.button(label="◀ Anterior", style=discord.ButtonStyle.secondary)
    async def btn_prev(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        self.current_page -= 1
        self._update_buttons()
        embed = await self.page_factory(self.current_page)
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Próximo ▶", style=discord.ButtonStyle.secondary)
    async def btn_next(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        self.current_page += 1
        self._update_buttons()
        embed = await self.page_factory(self.current_page)
        await interaction.response.edit_message(embed=embed, view=self)

    async def on_timeout(self) -> None:
        for item in self.children:
            item.disabled = True
