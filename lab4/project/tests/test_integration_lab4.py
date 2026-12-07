"""集成测试：跨 8 个服务模块完成一次点餐、配送、退款与统计闭环。

参与模块：auth、stores、cart、orders、payments、delivery、refunds、stats，
以及 job scheduler 与 repository。采用自底向上的集成顺序，底层仓储与领域
对象已在单元测试中验证，本组测试关注服务之间的接口与状态一致性。
"""

from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from app.config import Settings
from app.container import build_context
from app.domain.enums import OrderStatus, PaymentStatus, RefundStatus
from app.jobs.scheduler import Scheduler
from app.seed import DEMO_CODE, seed_demo_data

NOW = datetime(2026, 12, 2, 11, 0, 0)


class OrderIntegrationTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.ctx = build_context(Settings(data_dir=Path(self._tmp.name)))
        self.ids = seed_demo_data(self.ctx)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_order_delivery_refund_and_stats(self) -> None:
        # auth → stores：登录并读取菜单
        session = self.ctx.auth.login("13800000001", DEMO_CODE, now=NOW)
        customer = session.user_id
        self.assertEqual(self.ctx.auth.current_user(session.token, now=NOW).user_id, customer)
        address = self.ctx.users.default_address(customer)
        assert address is not None
        menu = self.ctx.stores.menu(self.ids["store_a"])
        self.assertTrue(menu and menu[0].dishes)

        # cart → orders：加购并下单
        self.ctx.cart.add_item(customer, self.ids["dish_a_hot"], 2)
        self.ctx.cart.add_item(customer, self.ids["dish_a_rice"], 1)
        order = self.ctx.orders.checkout(
            customer, address.address_id, now=NOW
        ).order
        self.assertIs(order.status, OrderStatus.PENDING_PAYMENT)

        # payments → orders → stores → delivery：支付、接单、出餐、取送
        self.ctx.orders.pay(order.order_id, customer, now=NOW)
        self.ctx.orders.merchant_accept(
            order.order_id, self.ids["merchant_a"], now=NOW
        )
        self.ctx.orders.mark_ready(order.order_id, self.ids["merchant_a"], now=NOW)
        task = self.ctx.repos.deliveries.by_order(order.order_id)
        assert task is not None
        self.ctx.delivery.grab(task.task_id, self.ids["rider"], now=NOW)
        self.ctx.delivery.pickup(task.task_id, self.ids["rider"], now=NOW)
        self.ctx.delivery.deliver(task.task_id, self.ids["rider"], now=NOW)
        self.ctx.orders.confirm_receipt(order.order_id, customer, now=NOW)
        self.ctx.orders.review(order.order_id, customer, 5, "配送及时")

        completed = self.ctx.repos.orders.get(order.order_id)
        self.assertIs(completed.status, OrderStatus.COMPLETED)
        self.assertEqual(
            self.ctx.payments.payment_of(order.order_id).status, PaymentStatus.PAID
        )

        # 统计模块读取订单与评价结果
        stats = self.ctx.stats.merchant_stats(
            self.ids["merchant_a"], day=datetime.now().date()
        )
        self.assertEqual(stats.order_count, 1)
        self.assertEqual(stats.revenue, completed.payable_amount)
        self.assertEqual(self.ctx.repos.reviews.by_order(order.order_id).rating, 5)

        # 第二笔订单走退款：refunds → payments → delivery → orders
        self.ctx.cart.add_item(customer, self.ids["dish_a_drink"], 4)
        second = self.ctx.orders.checkout(
            customer, address.address_id, now=NOW
        ).order
        self.ctx.orders.pay(second.order_id, customer, now=NOW)
        self.ctx.orders.merchant_accept(
            second.order_id, self.ids["merchant_a"], now=NOW
        )
        self.ctx.orders.mark_ready(
            second.order_id, self.ids["merchant_a"], now=NOW
        )
        refund = self.ctx.refunds.apply(second.order_id, customer, "餐品撒漏", now=NOW)
        refund = self.ctx.refunds.merchant_handle(
            refund.refund_id, self.ids["merchant_a"], approve=True, now=NOW
        )
        self.assertIs(refund.status, RefundStatus.APPROVED)
        refunded = self.ctx.repos.orders.get(second.order_id)
        self.assertIs(refunded.status, OrderStatus.REFUNDED)
        self.assertEqual(
            self.ctx.payments.payment_of(second.order_id).status,
            PaymentStatus.REFUNDED,
        )

        # scheduler：把待支付订单推到超时，验证定时任务层的接口
        self.ctx.cart.add_item(customer, self.ids["dish_a_hot"], 1)
        third = self.ctx.orders.checkout(
            customer, address.address_id, now=NOW
        ).order
        report = Scheduler(self.ctx).tick(NOW + timedelta(minutes=16))
        self.assertEqual(report.cancelled_unpaid, 1)
        self.assertIs(
            self.ctx.repos.orders.get(third.order_id).status,
            OrderStatus.CANCELLED,
        )

        # 通知与审计日志作为旁路结果一并校验
        self.assertGreater(
            self.ctx.notifications.unread_count(self.ids["merchant_a"]), 0
        )
        self.assertTrue(
            self.ctx.audit.query(target_id=order.order_id, limit=50)
        )


if __name__ == "__main__":
    unittest.main()
