void reorderList(ListNode* head) {
    if (!head) return;
    ListNode* slow = head;
    ListNode* fast = head;
    while (fast->next && fast->next->next) {
        slow = slow->next;
        fast = fast->next->next;
    }
    ListNode* curr = slow->next;
    slow->next = nullptr;
    ListNode* prev = nullptr;
    while (curr) {
        ListNode* next = curr->next;
        curr->next = prev;
        prev = curr;
        curr = next;
    }
    ListNode* up = head;
    while (prev) {
        ListNode* a = up->next;
        ListNode* b = prev->next;
        up->next = prev;
        prev->next = a;
        up = a;
        prev = b;
    }
}
