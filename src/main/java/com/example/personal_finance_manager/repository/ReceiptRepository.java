package com.example.personal_finance_manager.repository;

import com.example.personal_finance_manager.entity.Receipt;
import jakarta.persistence.LockModeType;
import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface ReceiptRepository extends JpaRepository<Receipt, Long> {

  List<Receipt> findByUserIdOrderByCreatedAtDesc(Long userId);

  Optional<Receipt> findByIdAndUserId(Long id, Long userId);

  @Lock(LockModeType.PESSIMISTIC_WRITE)
  @Query("select r from Receipt r where r.id = :id and r.user.id = :userId")
  Optional<Receipt> lockOwnedReceipt(@Param("id") Long id, @Param("userId") Long userId);
}
