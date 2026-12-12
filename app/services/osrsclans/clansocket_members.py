"""The clan's proven ClanSocket members, from the OSRSClans Clan Owner API.

OSRSClans lists a member only when a site account proved the name, so an
account it cannot prove is absent from the answer.
"""

from __future__ import annotations

from app.services.osrsclans.clan_owner import clan_owner_send


async def proven_members() -> dict[str, str]:
    """Return the RSN of each proven member, by account hash.

    Raises `OsrsClansError` when OSRSClans refuses or cannot be reached.
    """
    members = await clan_owner_send(
        lambda api, slug: api.list_clansocket_members(slug), "member list"
    )
    return {member.account_hash: member.rsn for member in members}
