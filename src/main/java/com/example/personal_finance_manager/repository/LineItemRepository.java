package com.example.personal_finance_manager.repository;

import com.example.personal_finance_manager.entity.LineItem;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

public interface LineItemRepository extends JpaRepository<LineItem, Long> {

  List<LineItem> findByReceiptIdOrderById(Long receiptId);
}
