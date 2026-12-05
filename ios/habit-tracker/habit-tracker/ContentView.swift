import SwiftUI

struct ContentView: View {
    var body: some View {
        VStack{
            HabitCard(
                habitName: "Pull-ups",
                streak: 7,
                isCheckedToday: true,
                backColor: .blue,
                onCheckIn: {}
            )
        }
        .padding()
    }
}

#Preview {
    ContentView()
}
