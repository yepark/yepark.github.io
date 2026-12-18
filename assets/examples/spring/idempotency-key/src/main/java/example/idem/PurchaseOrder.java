package example.idem;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "orders")
public class PurchaseOrder {
	@Id
	@GeneratedValue
	private Long id;

	private String item;

	private int quantity;

	protected PurchaseOrder() {
	}

	public PurchaseOrder(String item, int quantity) {
		this.item = item;
		this.quantity = quantity;
	}

	public Long getId() {
		return id;
	}

	public String getItem() {
		return item;
	}

	public int getQuantity() {
		return quantity;
	}
}
