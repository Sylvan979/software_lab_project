"""购物车子功能单元测试：覆盖增删改、库存校验与结算前检查（REQ-006、REQ-007）。"""

from __future__ import annotations

import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from app.config import Settings
from app.container import build_context
from app.domain.enums import DishStatus
from app.exceptions import ConflictError, NotFoundError, ValidationError
from app.seed import seed_demo_data


class CartUnitTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.ctx = build_context(Settings(data_dir=Path(self._tmp.name)))
        self.ids = seed_demo_data(self.ctx)
        self.customer = self.ids["customer"]
        self.store_a = self.ids["store_a"]
        self.hot = self.ids["dish_a_hot"]
        self.rice = self.ids["dish_a_rice"]
        self.salad = self.ids["dish_b_salad"]

    def tearDown(self) -> None:
        self._tmp.cleanup()

    # ------------------------------------------------------------------ #
    # 加入购物车
    # ------------------------------------------------------------------ #
    def test_add_new_item_creates_cart_and_binds_store(self) -> None:
        cart = self.ctx.cart.add_item(self.customer, self.hot, 2)
        self.assertEqual(cart.store_id, self.store_a)
        self.assertEqual(cart.total_quantity, 2)
        self.assertEqual(cart.goods_amount, Decimal("52.00"))

    def test_add_same_dish_merges_quantity(self) -> None:
        self.ctx.cart.add_item(self.customer, self.hot, 1)
        cart = self.ctx.cart.add_item(self.customer, self.hot, 2)
        self.assertEqual(cart.total_quantity, 3)

    def test_add_quantity_out_of_range(self) -> None:
        for quantity in (0, 100):
            with self.assertRaises(ValidationError):
                self.ctx.cart.add_item(self.customer, self.hot, quantity)

    def test_add_dish_from_other_store_is_rejected(self) -> None:
        self.ctx.cart.add_item(self.customer, self.hot, 1)
        with self.assertRaises(ConflictError):
            self.ctx.cart.add_item(self.customer, self.salad, 1)
        self.assertEqual(self.ctx.cart.get_cart(self.customer).total_quantity, 1)

    def test_add_closed_store_dish_is_rejected(self) -> None:
        self.ctx.stores.set_business_status(self.ids["merchant_b"], False)
        with self.assertRaises(ConflictError):
            self.ctx.cart.add_item(self.customer, self.salad, 1)

    def test_add_sold_out_dish_is_rejected(self) -> None:
        self.ctx.stores.update_dish(
            self.ids["merchant_a"], self.hot, stock=0
        )
        with self.assertRaises(ConflictError):
            self.ctx.cart.add_item(self.customer, self.hot, 1)

    def test_add_beyond_stock_is_rejected(self) -> None:
        self.ctx.stores.update_dish(self.ids["merchant_a"], self.hot, stock=2)
        with self.assertRaises(ConflictError):
            self.ctx.cart.add_item(self.customer, self.hot, 3)

    # ------------------------------------------------------------------ #
    # 修改与删除
    # ------------------------------------------------------------------ #
    def test_update_quantity_success(self) -> None:
        self.ctx.cart.add_item(self.customer, self.hot, 1)
        cart = self.ctx.cart.update_quantity(self.customer, self.hot, 3)
        self.assertEqual(cart.items[self.hot].quantity, 3)

    def test_update_missing_item_raises(self) -> None:
        with self.assertRaises(NotFoundError):
            self.ctx.cart.update_quantity(self.customer, self.hot, 2)

    def test_update_to_zero_removes_item_and_store(self) -> None:
        self.ctx.cart.add_item(self.customer, self.hot, 1)
        cart = self.ctx.cart.update_quantity(self.customer, self.hot, 0)
        self.assertEqual(cart.items, {})
        self.assertIsNone(cart.store_id)

    def test_update_over_ninety_nine_is_rejected(self) -> None:
        self.ctx.cart.add_item(self.customer, self.hot, 1)
        with self.assertRaises(ValidationError):
            self.ctx.cart.update_quantity(self.customer, self.hot, 100)

    def test_update_beyond_stock_is_rejected(self) -> None:
        self.ctx.cart.add_item(self.customer, self.hot, 1)
        self.ctx.stores.update_dish(self.ids["merchant_a"], self.hot, stock=2)
        with self.assertRaises(ConflictError):
            self.ctx.cart.update_quantity(self.customer, self.hot, 3)

    def test_remove_and_clear(self) -> None:
        self.ctx.cart.add_item(self.customer, self.hot, 1)
        self.ctx.cart.add_item(self.customer, self.rice, 1)
        cart = self.ctx.cart.remove_item(self.customer, self.hot)
        self.assertNotIn(self.hot, cart.items)
        cart = self.ctx.cart.clear(self.customer)
        self.assertEqual(cart.items, {})
        self.assertIsNone(cart.store_id)

    # ------------------------------------------------------------------ #
    # 汇总与结算检查
    # ------------------------------------------------------------------ #
    def test_summary_reports_missing_dish(self) -> None:
        self.ctx.cart.add_item(self.customer, self.hot, 1)
        self.ctx.repos.dishes.delete(self.hot)
        summary = self.ctx.cart.summary(self.customer)
        self.assertTrue(any("已不存在" in issue for issue in summary.issues))

    def test_summary_reports_sold_out_and_low_stock(self) -> None:
        self.ctx.cart.add_item(self.customer, self.hot, 2)
        self.ctx.stores.update_dish(self.ids["merchant_a"], self.hot, stock=1)
        summary = self.ctx.cart.summary(self.customer)
        self.assertTrue(any("库存仅剩" in issue for issue in summary.issues))

        dish = self.ctx.repos.dishes.get(self.hot)
        dish.status = DishStatus.SOLD_OUT
        self.ctx.repos.dishes.update(dish)
        summary = self.ctx.cart.summary(self.customer)
        self.assertTrue(any("已售罄" in issue for issue in summary.issues))

    def test_summary_reports_closed_store(self) -> None:
        self.ctx.cart.add_item(self.customer, self.hot, 1)
        self.ctx.stores.set_business_status(self.ids["merchant_a"], False)
        summary = self.ctx.cart.summary(self.customer)
        self.assertTrue(any("休息中" in issue for issue in summary.issues))

    def test_validate_rejects_empty_cart(self) -> None:
        with self.assertRaises(ConflictError):
            self.ctx.cart.validate_for_checkout(self.customer)

    def test_validate_rejects_below_min_order(self) -> None:
        self.ctx.stores.update_store(
            self.ids["merchant_a"], min_order_amount="100.00"
        )
        self.ctx.cart.add_item(self.customer, self.hot, 1)
        with self.assertRaises(ConflictError):
            self.ctx.cart.validate_for_checkout(self.customer)

    def test_validate_accepts_valid_cart(self) -> None:
        self.ctx.cart.add_item(self.customer, self.hot, 2)
        summary = self.ctx.cart.validate_for_checkout(self.customer)
        self.assertTrue(summary.can_checkout)
        self.assertEqual(summary.goods_amount, Decimal("52.00"))


if __name__ == "__main__":
    unittest.main()
