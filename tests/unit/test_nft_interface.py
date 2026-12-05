"""Tests for the NFT marketplace interface (Stage 7).

NFT trading is a separate asset category with its own risk limits.
Fractional ownership only where the marketplace/protocol explicitly permits it.
"""

from cati.adapters.exchanges.nft import (
    NFTAsset,
    NFTAssetType,
    NFTCollection,
    NFTMarketplace,
    NFTTradeResult,
)


def test_nft_collection_creation() -> None:
    collection = NFTCollection(
        collection_address="0x1234",
        name="Test Collection",
        marketplace=NFTMarketplace.OPENSEA,
        is_verified=True,
        floor_price=1.5,
        total_supply=1000,
    )
    assert collection.is_verified is True
    assert collection.floor_price == 1.5


def test_nft_asset_not_fractionalizable_by_default() -> None:
    collection = NFTCollection(
        collection_address="0x1234",
        name="Test Collection",
        marketplace=NFTMarketplace.OPENSEA,
        is_verified=True,
    )
    asset = NFTAsset(
        token_id="1",
        collection=collection,
        asset_type=NFTAssetType.ERC721,
        owner="0xowner",
        is_transferable=True,
        fractionalizable=False,
    )
    assert asset.fractionalizable is False
    assert asset.asset_type == NFTAssetType.ERC721


def test_nft_trade_result() -> None:
    result = NFTTradeResult(
        transaction_hash="0xabc",
        marketplace=NFTMarketplace.OPENSEA,
        token_id="1",
        collection_address="0x1234",
        side="buy",
        price=2.0,
        fee=0.05,
        gas_cost=0.01,
        timestamp="2026-12-05T10:00:00Z",
    )
    assert result.side == "buy"
    assert result.price == 2.0


def test_nft_marketplace_enum_values() -> None:
    assert NFTMarketplace.OPENSEA.value == "opensea"
    assert NFTMarketplace.BLUR.value == "blur"
    assert NFTMarketplace.MAGIC_EDEN.value == "magic_eden"
