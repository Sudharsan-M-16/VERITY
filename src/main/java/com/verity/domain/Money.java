
package com.verity.domain;

public record Money(long minor, String currency) {
    public Money {
        if (!"INR".equals(currency)) {
            throw new IllegalArgumentException("UNSUPPORTED_CURRENCY");
        }
    }

    public Money plus(Money other) {
        return new Money(Math.addExact(minor, other.minor), currency);
    }

    public Money minus(Money other) {
        return new Money(Math.subtractExact(minor, other.minor), currency);
    }
}
