void reorderList(ListNode* head) {
    if (!head) return;
    ListNode* slow = head;
    ListNode* fast = head;
    while (fast && fast->next) {
        slow = slow->next;
        fast = fast->next->next;
    }
    ListNode* prev = nullptr;
    ListNode* curr = slow->next;
    slow->next = nullptr;
    while (curr) {
        ListNode* next = curr->next;
        curr->next = prev;
        prev = curr;
        curr = next;
    }
    ListNode dummy;
    ListNode* tail = &dummy;
    ListNode* up = head;
    ListNode* down = prev;
    while (up && down && up != down) {
        tail->next = up;   up = up->next;     tail = tail->next;
        tail->next = down; down = down->next; tail = tail->next;
    }
    if (up) tail->next = up;
}
