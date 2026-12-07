"""实验四回归测试：覆盖本次修复的缺陷。"""

from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

from app.config import Settings
from app.container import build_context
from app.domain.enums import OrderStatus
from app.exceptions import PaymentError, ValidationError
from app.seed import seed_demo_data

NOW = datetime(2026, 12, 1, 12, 0, 0)


class Lab4RegressionTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.ctx = build_context(Settings(data_dir=Path(self._tmp.name)))
        self.ids = seed_demo_data(self.ctx)
        self.customer = self.ids["customer"]
        self.address = self.ctx.users.default_address(self.customer)
        assert self.address is not None

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _checkout(self):
        return self.ctx.orders.checkout(
            self.customer, self.address.address_id, now=NOW
        ).order

    def test_checkout_uses_current_price_and_consistent_amounts(self) -> None:
        """商家在加购后改价，订单明细与应付金额必须按当前价重算。"""
        self.ctx.cart.add_item(self.customer, self.ids["dish_a_hot"], 1)
        self.ctx.stores.update_dish(
            self.ids["merchant_a"], self.ids["dish_a_hot"], price="99.00"
        )

        order = self._checkout()

        item_total = sum(
            (item.unit_price * item.quantity for item in order.items), Decimal("0.00")
        )
        self.assertEqual(order.goods_amount, Decimal("99.00"))
        self.assertEqual(item_total, order.goods_amount)
        self.assertEqual(
            order.payable_amount,
            order.goods_amount + order.packing_fee + order.delivery_fee,
        )

    def test_accept_timeout_refund_failure_keeps_order_pending(self) -> None:
        """退款失败时不得取消订单，避免订单与资金流水不一致（REQ-016）。"""
        self.ctx.cart.add_item(self.customer, self.ids["dish_a_hot"], 1)
        order = self._checkout()
        self.ctx.orders.pay(order.order_id, self.customer, now=NOW)
        payment = self.ctx.payments.payment_of(order.order_id)
        assert payment is not None
        self.ctx.repos.payments.delete(payment.payment_id)

        before = self.ctx.users.get_user(self.ids["merchant_a"]).timeout_count
        with self.assertRaises(PaymentError):
            self.ctx.orders.handle_accept_timeout(
                order.order_id, NOW + timedelta(minutes=11)
            )

        current = self.ctx.repos.orders.get(order.order_id)
        self.assertIs(current.status, OrderStatus.PENDING_ACCEPTANCE)
        self.assertEqual(
            self.ctx.users.get_user(self.ids["merchant_a"]).timeout_count, before
        )

    def test_accept_timeout_refunds_and_cancels(self) -> None:
        """正常路径：退款成功后订单取消，商家超时次数加一。"""
        self.ctx.cart.add_item(self.customer, self.ids["dish_a_hot"], 1)
        order = self._checkout()
        self.ctx.orders.pay(order.order_id, self.customer, now=NOW)

        self.ctx.orders.handle_accept_timeout(
            order.order_id, NOW + timedelta(minutes=11)
        )

        current = self.ctx.repos.orders.get(order.order_id)
        self.assertIs(current.status, OrderStatus.CANCELLED)
        self.assertEqual(
            self.ctx.users.get_user(self.ids["merchant_a"]).timeout_count, 1
        )
        self.assertEqual(
            self.ctx.payments.payment_of(order.order_id).status.value, "refunded"
        )

    def test_delete_default_address_promotes_remaining(self) -> None:
        """删除默认地址后，新的默认地址标志与用户指针必须同时更新。"""
        second = self.ctx.users.add_address(
            self.customer,
            receiver="李四",
            phone="13800000009",
            detail="学生公寓 2 号楼 305 室",
            x_km=1.0,
            y_km=1.0,
        )
        self.ctx.users.delete_address(self.customer, self.address.address_id)

        current = self.ctx.users.get_user(self.customer)
        remaining = self.ctx.users.list_addresses(self.customer)
        self.assertEqual(current.default_address_id, second.address_id)
        self.assertEqual(len(remaining), 1)
        self.assertTrue(remaining[0].is_default)

    def test_update_address_rejects_invalid_fields(self) -> None:
        """修改地址与新增地址使用同一套校验，不能绕过门牌与坐标限制。"""
        with self.assertRaises(ValidationError):
            self.ctx.users.update_address(
                self.customer,
                self.address.address_id,
                receiver="张三",
                phone="13800000001",
                detail="短",
                x_km=1.0,
                y_km=1.0,
            )
        with self.assertRaises(ValidationError):
            self.ctx.users.update_address(
                self.customer,
                self.address.address_id,
                receiver="张三",
                phone="13800000001",
                detail="学生公寓 2 号楼 305 室",
                x_km=-1.0,
                y_km=1.0,
            )


if __name__ == "__main__":
    unittest.main()
