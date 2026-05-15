import { createContext, useContext, useState, useCallback, useEffect } from "react";
import { getFxRates } from "../services/api";

const CurrencyContext = createContext();

const LOCALES = { SGD: "en-SG", USD: "en-US" };

export function CurrencyProvider({ children }) {
  const [currency, setCurrency] = useState("SGD");
  const [rates, setRates] = useState({ USD_SGD: 1.35, SGD_USD: 0.741 });

  useEffect(() => {
    getFxRates()
      .then(setRates)
      .catch(() => {});
  }, []);

  const convert = useCallback(
    (amount, fromCurrency = "SGD") => {
      if (!amount || fromCurrency === currency) return amount ?? 0;
      if (fromCurrency === "USD" && currency === "SGD") return amount * rates.USD_SGD;
      if (fromCurrency === "SGD" && currency === "USD") return amount * rates.SGD_USD;
      return amount;
    },
    [currency, rates]
  );

  const fmt = useCallback(
    (amount, fromCurrency = "SGD") => {
      if (amount == null) return "—";
      const converted = convert(amount, fromCurrency);
      return new Intl.NumberFormat(LOCALES[currency] ?? "en-SG", {
        style: "currency",
        currency,
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      }).format(converted);
    },
    [currency, convert]
  );

  return (
    <CurrencyContext.Provider value={{ currency, setCurrency, rates, convert, fmt }}>
      {children}
    </CurrencyContext.Provider>
  );
}

export const useCurrency = () => useContext(CurrencyContext);
