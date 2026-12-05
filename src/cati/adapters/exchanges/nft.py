"""NFT marketplace integration interface.

Stage 7 — Provider integrations. NFT trading is supported as a separate
asset category through eligible marketplace integrations.

Security invariants:
- Fractional ownership only where the marketplace/protocol explicitly permits it.
- NFT-specific risk limits (not cryptocurrency assumptions).
- Authenticity, ownership, and transferability verified before trade.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class NFTMarketplace(str, Enum):
    """Supported NFT marketplaces (provider-neutral interface)."""

    OPENSEA = "opensea"
    BLUR = "blur"
    LOOKSRARE = "looksrare"
    MAGIC_EDEN = "magic_eden"


class NFTAssetType(str, Enum):
    ERC721 = "erc721"  # non-fungible
    ERC1155 = "erc1155"  # semi-fungible / fractional possible


@dataclass(frozen=True)
class NFTCollection:
    """An NFT collection with identity and authenticity info."""

    collection_address: str
    name: str
    marketplace: NFTMarketplace
    is_verified: bool
    floor_price: Optional[float] = None
    total_supply: Optional[int] = None


@dataclass(frozen=True)
class NFTAsset:
    """A single NFT asset."""

    token_id: str
    collection: NFTCollection
    asset_type: NFTAssetType
    owner: str
    is_transferable: bool
    last_sale_price: Optional[float] = None
    royalty_percentage: Optional[float] = None
    fractionalizable: bool = False


@dataclass(frozen=True)
class NFTTradeResult:
    """Result of an NFT buy/sell."""

    transaction_hash: str
    marketplace: NFTMarketplace
    token_id: str
    collection_address: str
    side: str  # "buy" or "sell"
    price: float
    fee: float
    gas_cost: float
    timestamp: str


class NFTMarketplacePort:
    """NFT marketplace integration contract.

    All NFT marketplace adapters implement this interface.
    """

    marketplace: NFTMarketplace

    async def authenticate(self, *, api_key_id: str) -> bool:
        raise NotImplementedError

    async def discover_collections(self) -> list[NFTCollection]:
        raise NotImplementedError

    async def get_asset(self, *, collection_address: str, token_id: str) -> NFTAsset:
        raise NotImplementedError

    async def get_floor_price(self, *, collection_address: str) -> Optional[float]:
        raise NotImplementedError

    async def get_recent_sales(self, *, collection_address: str, limit: int = 10) -> list[dict]:
        raise NotImplementedError

    async def buy(
        self, *, collection_address: str, token_id: str, max_price: float
    ) -> NFTTradeResult:
        raise NotImplementedError

    async def sell(self, *, collection_address: str, token_id: str, price: float) -> NFTTradeResult:
        raise NotImplementedError

    async def validate_fractionalizable(self, *, token_id: str) -> bool:
        """Return True only if the marketplace/protocol explicitly permits fractional ownership."""
        raise NotImplementedError
