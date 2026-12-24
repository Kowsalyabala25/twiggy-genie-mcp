import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "../services/api";
import type { CartResponse } from "../types/api";
import { useAuth } from "./AuthContext";

const EMPTY_CART: CartResponse = {
  restaurant_id: null,
  restaurant_name: null,
  restaurant_is_open: null,
  items: [],
  total_items: 0,
  total_amount: 0,
  estimated_eta_minutes: null,
  requires_high_value_confirm: false,
};

interface CartContextValue {
  cart: CartResponse;
  cartLoading: boolean;
  refreshCart: () => Promise<void>;
  setCartDirect: (next: CartResponse) => void;
  addToCart: (
    dishId: string,
    quantity?: number,
    replaceExistingRestaurant?: boolean,
  ) => Promise<CartResponse>;
  updateItemQuantity: (dishId: string, quantity: number) => Promise<CartResponse>;
  removeItem: (dishId: string) => Promise<CartResponse>;
  clearCart: () => Promise<void>;
}

const CartContext = createContext<CartContextValue | undefined>(undefined);

export function CartProvider({ children }: { children: React.ReactNode }) {
  const { user, token } = useAuth();
  const [cart, setCart] = useState<CartResponse>(EMPTY_CART);
  const [cartLoading, setCartLoading] = useState(false);

  const refreshCart = useCallback(async () => {
    if (!token || !user) {
      setCart(EMPTY_CART);
      return;
    }
    setCartLoading(true);
    try {
      const latest = await api.getCart();
      setCart(latest);
    } finally {
      setCartLoading(false);
    }
  }, [token, user]);

  useEffect(() => {
    if (token && user) {
      refreshCart().catch(() => {});
    } else {
      setCart(EMPTY_CART);
    }
  }, [token, user, refreshCart]);

  const setCartDirect = useCallback((next: CartResponse) => {
    setCart(next);
  }, []);

  const addToCart = useCallback(
    async (dishId: string, quantity = 1, replaceExistingRestaurant = false) => {
      const updated = await api.addToCart(dishId, quantity, replaceExistingRestaurant);
      setCart(updated);
      return updated;
    },
    [],
  );

  const updateItemQuantity = useCallback(async (dishId: string, quantity: number) => {
    const updated = await api.updateCartItem(dishId, quantity);
    setCart(updated);
    return updated;
  }, []);

  const removeItem = useCallback(async (dishId: string) => {
    const updated = await api.removeCartItem(dishId);
    setCart(updated);
    return updated;
  }, []);

  const clearCart = useCallback(async () => {
    const cleared = await api.clearCart();
    setCart(cleared);
  }, []);

  return (
    <CartContext.Provider
      value={{
        cart,
        cartLoading,
        refreshCart,
        setCartDirect,
        addToCart,
        updateItemQuantity,
        removeItem,
        clearCart,
      }}
    >
      {children}
    </CartContext.Provider>
  );
}

export function useCart(): CartContextValue {
  const ctx = useContext(CartContext);
  if (!ctx) throw new Error("useCart must be used within CartProvider");
  return ctx;
}
