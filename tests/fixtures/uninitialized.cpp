ListNode* reverseList(ListNode* head) {
    ListNode* prev;
    ListNode* curr = head;
    while (curr) {
        ListNode* next = curr->next;
        curr->next = prev;
        prev = curr;
        curr = next;
    }
    while (prev->next) prev = prev->next;
    return prev;
}
