package com.terraforming.ares.services.ai.dto;

import com.terraforming.ares.model.payments.Payment;
import lombok.Getter;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

@Getter
public class BuildContext {
    private final List<Payment> payments;
    private final Map<Integer, List<Integer>> inputParams;
    private final int cardId;

    public BuildContext(List<Payment> payments, Map<Integer, List<Integer>> inputParams, int cardId) {
        this.payments = payments;
        this.inputParams = inputParams;
        this.cardId = cardId;
    }

    public BuildContext(BuildContext copy) {
        // THE MAP WAS COPIED, ITS LISTS WERE NOT (12/13, CopyFidelityTest): `new HashMap<>(copy.getInputParams())` shares every
        // value list, so a projection that edits an input list of the copy edits the REAL game's build context. The lists are
        // deep-copied now; the Payment elements stay shared on purpose - every implementation is immutable (a final `value`, no
        // setters), and a deep copy would need a per-type factory for no state to protect.
        this(copy.getPayments() == null ? new ArrayList<>() : new ArrayList<>(copy.getPayments()),
                copy.getInputParams() == null ? new HashMap<>() : copy.getInputParams().entrySet().stream()
                        .collect(Collectors.toMap(Map.Entry::getKey,
                                entry -> entry.getValue() == null ? null : new ArrayList<>(entry.getValue()),
                                (first, second) -> first, HashMap::new)),
                copy.cardId);
    }

}
